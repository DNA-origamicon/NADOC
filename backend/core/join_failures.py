"""Typed, short-offset-independent Join rejections with inspectable evidence."""


class JoinConstructionFailure(ValueError):
    def __init__(self, message, *, code, details):
        super().__init__(message)
        self.code = code
        self.details = details

    def report(self):
        return dict(code=self.code, stage='construction', geometry_evaluated=False,
                    retry_short_offsets=False, details=self.details)
