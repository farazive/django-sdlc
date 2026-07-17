import logging

logger = logging.getLogger(__name__)


class UserAuditLogger:
    def log_edit(self, user, changed_fields):
        if not changed_fields:
            logger.info("user %s saved with no changes", user.username)
            return
        logger.info("user %s edited fields: %s", user.username, ", ".join(changed_fields))
