from __future__ import annotations

import check_phase7_migrations as validator

validator.HEAD = "20260719_0006"
validator.PREVIOUS_HEAD = "20260719_0005"
validator.DATABASES = (
    "earnpilot_phase9_empty_validation",
    "earnpilot_phase9_existing_validation",
)
validator.VALIDATION_PREFIX = "earnpilot_phase9_"


if __name__ == "__main__":
    validator.main()
