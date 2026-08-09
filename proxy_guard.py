"""Proxy anomaly detection and auto-recovery guard.

When a request through a proxy encounters EOF, connection reset, or timeout,
the guard immediately:
1. Cleans up old connections (closes the session)
2. Triggers a proxy availability check (deduplicated across threads)
3. Retrying requests wait at most 5 seconds for the check to complete
4. If check passes: clears cooldown, refreshes exit IP, retries with new connection
5. If check fails: maintains cooldown, blocks further requests

The guard never overwrites proxy config or changes StickyIP.
"""

from __future__ import annotations

import os
import threading
import time

_CA_BUNDLE = "C:\\certs\\cacert.pem"
if os.path.isfile(_CA_BUNDLE):
    os.environ.setdefault("CURL_CA_BUNDLE", _CA_BUNDLE)

from curl_cffi import requests as _curl_requests

# Error signatures that indicate proxy anomaly (IP switch, connection drop)
_ANOMALY_KEYWORDS = (
    "eof",
    "empty reply",
    "connection reset",
    "connection aborted",
    "connection broken",
    "broken pipe",
    "timeout",
    "timed out",
    "connection refused",
    "connection closed",
    "connection lost",
    "curl: (7)",   # CURLE_COULDNT_CONNECT
    "curl: (28)",  # CURLE_OPERATION_TIMEDOUT
    "curl: (35)",  # CURLE_SSL_CONNECT_ERROR
    "curl: (52)",  # CURLE_GOT_NOTHING
    "curl: (56)",  # CURLE_RECV_ERROR
)

_WAIT_TIMEOUT = 5.0       # max wait for concurrent check
_COOLDOWN_SECONDS = 30.0  # cooldown after failed check


class ProxyGuard:
    """Singleton: detects proxy anomalies and coordinates recovery.

    Thread-safe. Concurrent anomalies for the same proxy only trigger one
    health check; other threads wait at most _WAIT_TIMEOUT seconds.
    """

    _instance: "ProxyGuard | None" = None
    _instance_lock = threading.Lock()

    def __init__(self) -> None:
        self._state = "healthy"          # healthy | checking | cooldown
        self._state_lock = threading.Lock()
        self._check_done = threading.Event()
        self._check_done.set()           # initially "done" (no check in progress)
        self._exit_ip: str = ""
        self._cooldown_until: float = 0.0

    @classmethod
    def get(cls) -> "ProxyGuard":
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    @staticmethod
    def is_anomaly(exc: Exception) -> bool:
        """Check if an exception indicates a proxy anomaly."""
        msg = str(exc).lower()
        return any(kw in msg for kw in _ANOMALY_KEYWORDS)

    def recover(self, proxy: str, log=print) -> bool:
        """Trigger proxy recovery. Returns True if proxy is healthy.

        - If another thread is already checking, waits at most 5 seconds.
        - If in cooldown, returns False immediately.
        - Otherwise, performs health check and updates state.
        """
        proxy = str(proxy or "").strip()
        if not proxy:
            return True  # direct connection, nothing to recover

        with self._state_lock:
            state = self._state
            now = time.time()

            if state == "checking":
                # Another thread is already checking; wait for it
                need_check = False
            elif state == "cooldown" and now < self._cooldown_until:
                remaining = int(self._cooldown_until - now)
                log(f"  ❄️ 代理冷却中，剩余 {remaining}s")
                return False
            else:
                # Trigger check
                self._state = "checking"
                self._check_done.clear()
                need_check = True

        if not need_check:
            # Wait for ongoing check (max 5 seconds)
            if not self._check_done.wait(timeout=_WAIT_TIMEOUT):
                log(f"  ⚠️ 等待代理检测超时({_WAIT_TIMEOUT:.0f}s)，尝试继续")
            with self._state_lock:
                return self._state == "healthy"

        # Perform the health check
        log("  🔍 检测代理可用性...")
        ok = self._run_health_check(proxy, log=log)

        with self._state_lock:
            if ok:
                self._state = "healthy"
                self._cooldown_until = 0.0
            else:
                self._state = "cooldown"
                self._cooldown_until = time.time() + _COOLDOWN_SECONDS
            self._check_done.set()

        return ok

    def _run_health_check(self, proxy: str, log=print) -> bool:
        """Check proxy health: test connectivity + refresh exit IP."""
        # Step 1: Test connectivity to target
        try:
            r = _curl_requests.get(
                "https://accounts.x.ai/",
                proxy=proxy,
                timeout=10,
                impersonate="chrome",
            )
            if r.status_code >= 500:
                log(f"  ❌ 代理检测: 目标返回 HTTP {r.status_code}")
                return False
        except Exception as e:
            log(f"  ❌ 代理检测失败: {e}")
            return False

        # Step 2: Refresh exit IP info
        try:
            ip_r = _curl_requests.get(
                "https://api.ipify.org?format=json",
                proxy=proxy,
                timeout=8,
                impersonate="chrome",
            )
            if ip_r.status_code == 200:
                new_ip = str(ip_r.json().get("ip") or "").strip()
                if new_ip:
                    old_ip = self._exit_ip
                    self._exit_ip = new_ip
                    if old_ip and old_ip != new_ip:
                        log(f"  🔄 代理已恢复，出口IP变更: {old_ip} → {new_ip}")
                    else:
                        log(f"  ✅ 代理已恢复，出口IP: {new_ip}")
                    return True
        except Exception:
            pass  # IP check failed but target is reachable

        log("  ✅ 代理已恢复（出口IP获取失败，不影响使用）")
        return True

    @property
    def exit_ip(self) -> str:
        return self._exit_ip

    @property
    def state(self) -> str:
        with self._state_lock:
            return self._state


class GuardedSession:
    """Wraps curl_cffi Session with transparent proxy anomaly recovery.

    - On EOF/connection reset/timeout: closes old session, triggers ProxyGuard.recover()
    - If recovery succeeds: creates fresh session (new TCP connections) and retries once
    - If recovery fails: re-raises the original exception
    - Thread-safe: concurrent anomalies for the same proxy only trigger one check

    The session_factory is a zero-arg callable that returns a fresh
    curl_cffi.requests.Session with the correct proxy and cookies configured.
    """

    def __init__(self, session_factory, proxy: str = "", log=print):
        object.__setattr__(self, "_factory", session_factory)
        object.__setattr__(self, "_proxy", str(proxy or "").strip())
        object.__setattr__(self, "_log", log)
        object.__setattr__(self, "_session", session_factory())
        object.__setattr__(self, "_guard", ProxyGuard.get())

    def _recreate(self):
        """Close old session and create a fresh one (new TCP connections)."""
        try:
            self._session.close()
        except Exception:
            pass
        object.__setattr__(self, "_session", self._factory())

    def get(self, *args, **kwargs):
        return self._guarded("get", *args, **kwargs)

    def post(self, *args, **kwargs):
        return self._guarded("post", *args, **kwargs)

    def _guarded(self, method, *args, **kwargs):
        try:
            return getattr(self._session, method)(*args, **kwargs)
        except Exception as exc:
            if not self._proxy or not self._guard.is_anomaly(exc):
                raise
            self._log(f"  ⚠️ 代理异常({type(exc).__name__}): {str(exc)[:120]}")
            if self._guard.recover(self._proxy, log=self._log):
                self._recreate()
                self._log("  🔄 代理已恢复，新连接重试...")
                return getattr(self._session, method)(*args, **kwargs)
            raise

    def close(self):
        try:
            self._session.close()
        except Exception:
            pass

    def __getattr__(self, name):
        """Delegate unknown attributes to the underlying session."""
        return getattr(self._session, name)

    def __setattr__(self, name, value):
        """Delegate attribute assignment to the underlying session."""
        setattr(self._session, name, value)


def guarded_request(fn, *, proxy: str = "", log=print):
    """Execute a one-off request function with proxy anomaly recovery.

    For session-based requests, prefer GuardedSession which can recreate
    the session (cleaning up old TCP connections). This helper is for
    standalone requests.post() / requests.get() calls.
    """
    guard = ProxyGuard.get()
    try:
        return fn()
    except Exception as exc:
        if not proxy or not guard.is_anomaly(exc):
            raise
        log(f"  ⚠️ 代理异常({type(exc).__name__}): {str(exc)[:120]}")
        if guard.recover(proxy, log=log):
            log("  🔄 代理已恢复，重试...")
            return fn()
        raise
