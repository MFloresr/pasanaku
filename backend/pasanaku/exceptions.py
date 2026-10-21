from rest_framework.views import exception_handler


class BusinessRuleError(Exception):
    """A Pasanaku rule is not met (for example, closing a round with unpaid contributions)."""

    def __init__(self, message: str, status_code: int = 400, code: str = "business_rule"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def api_exception_handler(exc, context):
    """Errors as JSON `{"detail", "code"}`; rule violations become 400/403/409 with their own message."""
    from rest_framework.response import Response

    if isinstance(exc, BusinessRuleError):
        return Response({"detail": exc.message, "code": exc.code}, status=exc.status_code)
    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict) and "code" not in response.data:
        response.data["code"] = "validation_error" if response.status_code == 400 else "error"
    return response
