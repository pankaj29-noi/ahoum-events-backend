from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler


class Conflict(APIException):
    status_code = 409


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    if (
        isinstance(exc, ValidationError)
        and isinstance(response.data, list)
        and len(response.data) == 1
    ):
        response.data = {"detail": response.data[0]}
    data = response.data
    detail = data.get("detail") if isinstance(data, dict) else None
    if isinstance(detail, str):
        code = getattr(detail, "code", "error")
        if isinstance(data.get("code"), str):
            code = str(data["code"])
    else:
        if isinstance(data, dict):
            detail = " ".join(
                f"{field}: {' '.join(map(str, messages))}" for field, messages in data.items()
            )
        else:
            detail = " ".join(map(str, data))
        code = "validation_error"
    response.data = {"detail": str(detail), "code": code}
    return response


class Missing(APIException):
    status_code = 404
