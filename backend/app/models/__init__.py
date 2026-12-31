"""SQLAlchemy database models."""

from app.models.auth_security import (
    AuthSession,
    EmailVerificationChallenge,
    ExternalAuthIdentity,
    PasswordResetToken,
    PendingRegistration,
)
from app.models.document import DocumentPage, StudyDocument
from app.models.mentor import MentorConversation, MentorMessage, MentorUsage
from app.models.adaptive import AdaptiveSession, AdaptiveSessionItem
from app.models.mistake import MistakeOccurrence, MistakeRecord, MistakeRetrySession
from app.models.mock_exam import (
    MockExam,
    MockExamAttempt,
    MockExamQuestion,
    MockExamResponse,
    MockExamSection,
)
from app.models.planner import StudyPlan, StudyPlanTask
from app.models.prerequisite import TopicPrerequisite
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard, RevisionLog
from app.models.storage import PendingStorageDeletion
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.user import User
from app.models.viva import VivaSession, VivaTurn

__all__ = [
    "User",
    "AuthSession",
    "ExternalAuthIdentity",
    "PendingRegistration",
    "EmailVerificationChallenge",
    "PasswordResetToken",
    "Subject",
    "StudyDocument",
    "DocumentPage",
    "SyllabusAnalysis",
    "SyllabusTopic",
    "PyqAnalysis",
    "PyqQuestion",
    "QuizQuestionBank",
    "QuizAttempt",
    "QuizResponse",
    "TopicPrerequisite",
    "StudyPlan",
    "StudyPlanTask",
    "VivaSession",
    "VivaTurn",
    "RevisionCard",
    "RevisionLog",
    "MentorConversation",
    "MentorMessage",
    "MentorUsage",
    "MistakeRecord",
    "MistakeOccurrence",
    "MistakeRetrySession",
    "MockExam",
    "MockExamSection",
    "MockExamQuestion",
    "MockExamAttempt",
    "MockExamResponse",
    "PendingStorageDeletion",
]
