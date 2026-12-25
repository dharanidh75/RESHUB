class ServiceError(Exception):
    """Only fixed, client-safe explanations belong in this exception."""
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail
