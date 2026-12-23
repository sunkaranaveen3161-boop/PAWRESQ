# Import every model here so Alembic and Base.metadata can see all tables.
from app.models.animal import (  # noqa: F401
    AnimalHealthRecord,
    AnimalProfile,
    Gender,
    HealthRecordType,
    HealthReminder,
    ReminderStatus,
    ReminderType,
)
from app.models.emergency import (  # noqa: F401
    AIDescriptionStatus,
    AnimalType,
    EmergencyReport,
    EmergencyStatus,
    EmergencyStatusHistory,
    EmergencyType,
)
from app.models.lost_found import (  # noqa: F401
    LostFoundMatch,
    LostFoundReport,
    LostFoundStatus,
    LostFoundType,
    MatchingStatus,
)
from app.models.notification import Notification, NotificationType  # noqa: F401
from app.models.rescuer import (  # noqa: F401
    ApprovalStatus,
    AssignmentStatus,
    AvailabilityStatus,
    EmergencyAssignment,
    RescuerProfile,
)
from app.models.upload import DocumentType, Upload, UploadPurpose, UploadStatus  # noqa: F401
from app.models.user import AccountStatus, User, UserRole  # noqa: F401
