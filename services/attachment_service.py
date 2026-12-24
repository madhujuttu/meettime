"""
Document Attachment Service for MeetTime V2.
Manages adding, opening, and verifying local files attached to meetings.
"""
import os
import sys
import subprocess
import logging
from typing import Tuple, List, Optional
from database.models import MeetingAttachment
from database.database import DatabaseManager

logger = logging.getLogger("MeetTime.Attachment")


class AttachmentService:
    ALLOWED_EXTENSIONS = {
        ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".csv",
        ".pptx", ".ppt", ".txt", ".png", ".jpg", ".jpeg",
        ".zip", ".md"
    }

    @classmethod
    def is_allowed_extension(cls, file_path: str) -> bool:
        ext = os.path.splitext(file_path)[1].lower()
        return ext in cls.ALLOWED_EXTENSIONS

    @classmethod
    def add_attachment(cls, db: DatabaseManager, meeting_id: int, file_path: str) -> Tuple[bool, Optional[MeetingAttachment], str]:
        """
        Validate local file and record its reference in SQLite.
        Returns: (success, attachment_obj, error_message)
        """
        if not file_path or not os.path.exists(file_path):
            return False, None, "File does not exist on disk."

        if not os.path.isfile(file_path):
            return False, None, "Selected path is not a file."

        if not cls.is_allowed_extension(file_path):
            allowed_str = ", ".join(sorted(list(cls.ALLOWED_EXTENSIONS)))
            return False, None, f"Unsupported file type. Supported types: {allowed_str}"

        try:
            file_name = os.path.basename(file_path)
            file_type = os.path.splitext(file_path)[1].lower()
            file_size = os.path.getsize(file_path)

            attachment = MeetingAttachment(
                meeting_id=meeting_id,
                file_name=file_name,
                file_path=os.path.abspath(file_path),
                file_type=file_type,
                file_size=file_size
            )
            att_id = db.add_meeting_attachment(attachment)
            attachment.id = att_id
            return True, attachment, ""
        except Exception as e:
            logger.error(f"Failed to record attachment: {e}")
            return False, None, f"Failed to record attachment: {e}"

    @classmethod
    def open_file(cls, file_path: str) -> Tuple[bool, str]:
        """
        Launch document using Windows default registered application.
        Returns: (success, error_message)
        """
        if not file_path or not os.path.exists(file_path):
            return False, f"File not found: '{file_path}'. It may have been moved or deleted."

        try:
            if sys.platform == "win32":
                os.startfile(file_path)
                return True, ""
            else:
                subprocess.Popen(["xdg-open", file_path])
                return True, ""
        except Exception as e:
            logger.error(f"Error opening attachment '{file_path}': {e}")
            return False, f"Could not launch file: {e}"

    @classmethod
    def delete_attachment(cls, db: DatabaseManager, attachment_id: int) -> bool:
        """Remove attachment reference from DB."""
        return db.delete_meeting_attachment(attachment_id)
