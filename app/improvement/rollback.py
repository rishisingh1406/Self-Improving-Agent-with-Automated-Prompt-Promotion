from app.db.repositories import PromptRegistry


class RollbackManager:
    """
    Handles rollback of an agent's production prompt.

    Rollback never deletes prompt history.

    Instead, it changes which existing prompt version is active.
    This preserves the complete version history and changelog.
    """

    def __init__(self, registry: PromptRegistry):
        self.registry = registry

    # ========================================================
    # ROLLBACK
    # ========================================================

    def rollback(
        self,
        agent_id,
        target_version: int,
        reason: str = "Production rollback.",
        approved_by: str = "system",
    ):
        """
        Roll back production to an existing prompt version.

        The target version must already exist and must be
        eligible for production activation.

        Returns the newly active prompt.
        """

        target_prompt = self.registry.get_prompt(
            agent_id=agent_id,
            version=target_version,
        )

        if target_prompt is None:
            raise ValueError(
                f"Cannot rollback: prompt version "
                f"{target_version} does not exist."
            )

        # ----------------------------------------------------
        # A rollback must not activate an unapproved candidate.
        # ----------------------------------------------------

        if target_prompt.approval_status != "approved":
            raise PermissionError(
                "Cannot rollback to a prompt that has not "
                "been approved."
            )

        # ----------------------------------------------------
        # Already active
        # ----------------------------------------------------

        active_prompt = self.registry.get_active_prompt(
            agent_id
        )

        if active_prompt is not None:

            if active_prompt.version == target_version:
                return active_prompt

        # ----------------------------------------------------
        # Promote the approved historical version.
        #
        # We intentionally use the registry's promotion
        # mechanism so that active/inactive state and
        # changelog behavior remain centralized.
        # ----------------------------------------------------

        promoted = self.registry.promote_prompt(
            agent_id=agent_id,
            version=target_version,
            reason=reason,
            approved_by=approved_by,
        )

        return promoted

    # ========================================================
    # ROLLBACK TO PREVIOUS VERSION
    # ========================================================

    def rollback_to_previous(
        self,
        agent_id,
        reason: str = "Rollback to previous production prompt.",
        approved_by: str = "system",
    ):
        """
        Roll back production to the prompt version immediately
        preceding the currently active production version.

        Returns the newly active prompt.
        """

        active_prompt = self.registry.get_active_prompt(
            agent_id
        )

        if active_prompt is None:
            raise ValueError(
                "Cannot rollback because the agent has "
                "no active production prompt."
            )

        if active_prompt.version <= 1:
            raise ValueError(
                "Cannot rollback because the active prompt "
                "has no previous version."
            )

        previous_version = active_prompt.version - 1

        return self.rollback(
            agent_id=agent_id,
            target_version=previous_version,
            reason=reason,
            approved_by=approved_by,
        )