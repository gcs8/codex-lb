_bind_host = "127.0.0.1"


def set_metrics_bind_host(host: str) -> None:
    global _bind_host
    _bind_host = host


def get_metrics_bind_host() -> str:
    return _bind_host
