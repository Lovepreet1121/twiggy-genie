"""One error type used everywhere. The REST API turns it into JSON,
the MCP server turns it into a tool error. Both carry a short code the agent can read."""


class ServiceError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 400, **extra):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.extra = extra

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, **self.extra}
