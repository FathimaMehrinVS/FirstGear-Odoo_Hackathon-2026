import json
import logging
from uuid import uuid4

logger = logging.getLogger("uvicorn.error")


async def log_request(request, call_next):
    request_id = uuid4().hex
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        logger.info(json.dumps(dict(request_id=request_id, method=request.method,
                                    route=getattr(request.scope.get("route"), "path", None),
                                    status=status)))
