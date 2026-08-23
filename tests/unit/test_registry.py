from app.db.database import SessionLocal
from app.db.repositories import PromptRegistry


def main():
    db = SessionLocal()

    try:
        registry = PromptRegistry(db)

        # =====================================================
        # 1. GET OR CREATE AGENT
        # =====================================================

        agent = registry.get_agent(
            "knowledge-graph-rag"
        )

        if agent is None:
            agent = registry.create_agent(
                name="knowledge-graph-rag",
                description=(
                    "Knowledge Graph RAG agent "
                    "from Project 3."
                ),
            )

            print(
                f"Created agent: {agent.name}"
            )
        else:
            print(
                f"Using existing agent: {agent.name}"
            )

        # =====================================================
        # 2. CREATE NEW PROMPT VERSION
        # =====================================================

        current_prompt = registry.get_active_prompt(
            agent.id
        )

        parent_version = (
            current_prompt.version
            if current_prompt is not None
            else None
        )

        prompt = registry.create_prompt_version(
            agent_id=agent.id,
            prompt_text=(
                "You are a Knowledge Graph RAG agent. "
                "Answer using grounded evidence."
            ),
            change_reason=(
                "Test prompt version creation."
            ),
            parent_version=parent_version,
            overall_score=0.70,
            faithfulness_score=0.80,
            relevancy_score=0.68,
            correctness_score=0.62,
        )

        print(
            f"\nCreated prompt version: v{prompt.version}"
        )

        # =====================================================
        # 3. PROMOTE PROMPT
        # =====================================================

        promoted = registry.promote_prompt(
            agent_id=agent.id,
            version=prompt.version,
            reason=(
                "Test promotion of new prompt version."
            ),
            approved_by="human",
        )

        print(
            f"Production prompt: v{promoted.version}"
        )

        # =====================================================
        # 4. VERIFY ACTIVE PROMPT
        # =====================================================

        active = registry.get_active_prompt(
            agent.id
        )

        print(
            f"Active prompt: v{active.version}"
        )

        # =====================================================
        # 5. LIST ALL PROMPT VERSIONS
        # =====================================================

        versions = registry.list_versions(
            agent.id
        )

        print("\nPrompt Versions:")

        for version in versions:
            status = (
                "ACTIVE"
                if version.active
                else "inactive"
            )

            print(
                f"  v{version.version} | "
                f"{status} | "
                f"score={version.overall_score} | "
                f"parent=v{version.parent_version}"
            )

        # =====================================================
        # 6. ROLLBACK
        # =====================================================

        # Select an older version if one exists.
        older_versions = [
            version
            for version in versions
            if version.version != active.version
        ]

        if older_versions:
            rollback_version = older_versions[-1]

            rolled_back = registry.rollback(
                agent_id=agent.id,
                version=rollback_version.version,
                reason=(
                    "Testing prompt rollback "
                    "capability."
                ),
                approved_by="human",
            )

            print(
                f"\nRolled back to: "
                f"v{rolled_back.version}"
            )

            active_after_rollback = (
                registry.get_active_prompt(
                    agent.id
                )
            )

            print(
                f"Active after rollback: "
                f"v{active_after_rollback.version}"
            )

        else:
            print(
                "\nRollback skipped: "
                "no older prompt version exists."
            )

        # =====================================================
        # 7. DISPLAY CHANGELOG
        # =====================================================

        changelog = registry.get_changelog(
            agent.id
        )

        print("\nPrompt Changelog:")

        if not changelog:
            print("  No changelog entries found.")

        else:
            for entry in changelog:
                from_version = (
                    f"v{entry.from_version}"
                    if entry.from_version is not None
                    else "None"
                )

                print(
                    f"  {entry.action.upper()} | "
                    f"{from_version} → "
                    f"v{entry.to_version} | "
                    f"reason={entry.reason} | "
                    f"before={entry.before_score} | "
                    f"after={entry.after_score} | "
                    f"margin={entry.improvement_margin}"
                )

        # =====================================================
        # 8. FINAL STATE
        # =====================================================

        final_active = registry.get_active_prompt(
            agent.id
        )

        print("\n" + "=" * 60)
        print("PROMPT REGISTRY TEST COMPLETE")
        print("=" * 60)

        print(
            f"Agent: {agent.name}"
        )

        print(
            f"Total versions: "
            f"{len(versions)}"
        )

        print(
            f"Current production version: "
            f"v{final_active.version}"
        )

        print(
            f"Changelog entries: "
            f"{len(changelog)}"
        )

        print("=" * 60)

    finally:
        db.close()


if __name__ == "__main__":
    main()