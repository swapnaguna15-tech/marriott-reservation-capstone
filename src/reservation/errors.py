"""Domain exceptions for reservation booking."""


class NotAvailable(Exception):
    """Item cannot be held: overlapping confirmed stay or unexpired pending hold."""


class ApprovalRequired(Exception):
    """confirm and refund-on-cancel require a non-empty approved_by."""


class InvalidTransition(Exception):
    """Booking is not in a state that allows this operation."""


class NotFound(Exception):
    """Unknown booking_id."""
