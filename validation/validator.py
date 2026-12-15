
import json
from pathlib import Path

# Load simulated warehouse configuration
PROJECT_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_DIR / "config" / "warehouse.json"

# Approved WH01 configuration baseline
APPROVED_CONFIG_VERSION = "WH01-1.0"


def validate_missions(model_output):
    """
    Validate JSON missions against the approved WH01 configuration.

    Returns:
        (True, validated_data) if all missions are valid.
        (False, error_message) otherwise.

    SAF-REQ-06:
        Reject missions if the warehouse configuration is missing,
        invalid, or does not match the approved configuration version.
    """

    # Step 1: Parse mission JSON
    try:
        data = json.loads(model_output)
    except (json.JSONDecodeError, TypeError):
        return False, "Invalid JSON format"

    # Step 2: Load warehouse configuration
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as file:
            warehouse = json.load(file)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False, "Warehouse configuration unavailable or invalid"

    # Step 3: Verify approved warehouse configuration
    if not isinstance(warehouse, dict):
        return False, "Invalid warehouse configuration structure"

    if warehouse.get("warehouse_id") != "WH01":
        return False, "Unapproved warehouse configuration ID"

    if warehouse.get("config_version") != APPROVED_CONFIG_VERSION:
        return False, "Unapproved warehouse configuration version"

    # Check required configuration fields
    required_config_fields = {
        "uavs",
        "zones",
        "pallet_locations",
        "allowed_tasks"
    }

    for field in required_config_fields:
        values = warehouse.get(field)

        if (
            not isinstance(values, list)
            or not values
            or not all(isinstance(value, str) for value in values)
        ):
            return False, f"Invalid warehouse configuration field: {field}"

    # Validate clarification limit configuration
    max_attempts = warehouse.get("max_clarification_attempts")

    if (
        not isinstance(max_attempts, int)
        or isinstance(max_attempts, bool)
        or max_attempts < 1
    ):
        return False, "Invalid warehouse clarification configuration"

    # Step 4: Validate mission JSON structure
    if not isinstance(data, dict):
        return False, "JSON root must be an object"

    if set(data.keys()) != {"missions"}:
        return False, "JSON must contain exactly the 'missions' field"

    missions = data["missions"]

    if not isinstance(missions, list) or not missions:
        return False, "Missions must be a non-empty list"

    # Step 5: Validate each mission
    used_uavs = set()

    for index, mission in enumerate(missions, start=1):

        if not isinstance(mission, dict):
            return False, f"Mission {index}: must be an object"

        required_fields = {"uav_id", "task", "location"}

        if set(mission.keys()) != required_fields:
            return False, f"Mission {index}: incorrect fields"

        uav_id = mission["uav_id"]
        task = mission["task"]
        location = mission["location"]

        # Check field types
        if not all(
            isinstance(value, str)
            for value in [uav_id, task, location]
        ):
            return False, f"Mission {index}: fields must be strings"

        # Check registered UAV ID
        if uav_id not in warehouse["uavs"]:
            return False, f"Mission {index}: unknown UAV {uav_id}"

        # Prevent duplicate UAV assignments (MR-01)
        if uav_id in used_uavs:
            return False, f"Mission {index}: duplicate UAV {uav_id}"

        used_uavs.add(uav_id)

        # Check allowed inspection task
        if task not in warehouse["allowed_tasks"]:
            return False, f"Mission {index}: task not allowed"

        # Check location according to task
        if task == "inspect_zone":
            if location not in warehouse["zones"]:
                return False, f"Mission {index}: invalid zone {location}"

        elif task == "inspect_pallet":
            if location not in warehouse["pallet_locations"]:
                return False, f"Mission {index}: invalid pallet {location}"

        else:
            return False, f"Mission {index}: unsupported task"

    # Step 6: All missions passed validation
    return True, data



# Standalone test
if __name__ == "__main__":

    test_command = """
    {
      "missions": [
        {
          "uav_id": "2",
          "task": "inspect_zone",
          "location": "A"
        }
      ]
    }
    """

    valid, result = validate_missions(test_command)

    print("Validation result:", valid)
    print("Details:", result)
