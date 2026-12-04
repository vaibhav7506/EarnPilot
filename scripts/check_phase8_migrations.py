from __future__ import annotations

import check_phase7_migrations as validator

validator.HEAD = "20260719_0005"
validator.PREVIOUS_HEAD = "20260719_0004"
validator.DATABASES = (
    "earnpilot_phase8_empty_validation",
    "earnpilot_phase8_existing_validation",
)
validator.VALIDATION_PREFIX = "earnpilot_phase8_"


if __name__ == "__main__":
    validator.main()
