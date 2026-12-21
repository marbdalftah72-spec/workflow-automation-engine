"""Exception hierarchy for the workflow engine."""


class WorkflowError(Exception):
    """Base class for all engine errors."""


class ValidationError(WorkflowError):
    """Raised when a workflow definition is invalid."""

    def __init__(self, message, errors=None):
        super().__init__(message)
        self.errors = list(errors or [message])


class ExecutionError(WorkflowError):
    """Raised when a step or workflow fails during execution."""


class NotFoundError(WorkflowError):
    """Raised when a workflow, run, or handler cannot be found."""


class CycleError(ValidationError):
    """Raised when step dependencies form a cycle."""


class ConditionError(WorkflowError):
    """Raised when a condition expression cannot be evaluated."""


class TemplateError(WorkflowError):
    """Raised when a template variable cannot be resolved."""


class PersistenceError(WorkflowError):
    """Raised when reading or writing persisted state fails."""


class RegistryError(WorkflowError):
    """Raised for duplicate or unknown task handlers."""
