import uuid

import grpc
from structlog import contextvars


class RequestIdInterceptor(grpc.ServerInterceptor):
    def intercept_service(self, continuation, handler_call_details):
        metadata = dict(handler_call_details.invocation_metadata or [])
        request_id = metadata.get("x-request-id", uuid.uuid4().hex)

        handler = continuation(handler_call_details)
        if handler is None:
            return None

        def unary_unary_wrapper(request, context):
            contextvars.bind_contextvars(request_id=request_id)
            try:
                return handler.unary_unary(request, context)  # type: ignore
            finally:
                contextvars.clear_contextvars()

        def unary_stream_wrapper(request, context):
            contextvars.bind_contextvars(request_id=request_id)
            try:
                yield from handler.unary_stream(request, context)  # type: ignore
            finally:
                contextvars.clear_contextvars()

        # Wrap only the RPC type used
        if handler.unary_unary:
            return grpc.unary_unary_rpc_method_handler(
                unary_unary_wrapper,
                request_deserializer=handler.request_deserializer,
                response_serializer=handler.response_serializer,
            )

        if handler.unary_stream:
            return grpc.unary_stream_rpc_method_handler(
                unary_stream_wrapper,
                request_deserializer=handler.request_deserializer,
                response_serializer=handler.response_serializer,
            )

        return handler
