import os

from starlette.responses import StreamingResponse


class PrivateFileResponse(StreamingResponse):
    def __init__(self, stream, media_type, disposition):
        self.stream = stream
        def chunks():
            while chunk := stream.read(65536):
                yield chunk
        try:
            size = os.fstat(stream.fileno()).st_size
            super().__init__(chunks(), media_type=media_type, headers={
                "Content-Length": str(size), "Content-Disposition": disposition,
                "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
            })
        except BaseException:
            stream.close()
            raise

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.stream.close()
