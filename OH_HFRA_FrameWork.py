import socket
from pathlib import Path
import os

import pandas as pd
import yaml
from hdbcli import dbapi



# -------------------------
# Config and input helpers
# -------------------------
def load_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def require_keys(data: dict, keys: list[str], scope: str) -> None:
    missing = [k for k in keys if not data.get(k)]
    if missing:
        raise ValueError(f"Missing required keys in {scope}: {', '.join(missing)}")


def build_output_path(output_dir: Path, file_name: str) -> Path:
    file_path = Path(file_name)
    suffix = file_path.suffix or ".xlsx"
    base_name = file_path.stem
    
    # If filename already has extension (e.g., "file.csv"), don't add underscore
    if file_path.suffix:
        candidate = output_dir / file_name
    else:
        candidate = output_dir / f"{base_name}_{suffix}"

    index = 0
    while candidate.exists():
        if file_path.suffix:
            # For files with extension, insert index before extension
            candidate = output_dir / f"{base_name}_{index}{suffix}"
        else:
            candidate = output_dir / f"{base_name}_{index}{suffix}"
        index += 1

    return candidate


def validate_input_paths(path_map: dict[str, Path]) -> None:
    missing = [f"{name}: {path}" for name, path in path_map.items() if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "One or more required input files were not found:\n"
            + "\n".join(missing)
            + "\nSet local_inputs.base_dir in config.yaml or SCE_MAP3D_INPUT_BASE_DIR "
            "to the folder containing the Map3D files."
        )


def resolve_local_input_paths(config: dict) -> dict[str, Path]:
    """Resolve paths to the 3 Map3D CSV files."""
    local_inputs = config.get("local_inputs", {})

    default_base_dir = Path(__file__).resolve().parent
    env_base_dir = os.getenv("SCE_MAP3D_INPUT_BASE_DIR")
    base_dir = Path(env_base_dir or local_inputs.get("base_dir") or default_base_dir)

    default_files = {
        "transPole_path": "cGIS_TransPole_HFRA.csv",
        "tower_path": "cGIS_Tower_HFRA.csv",
        "pole_path": "cGIS_Pole_HFRA.csv",
    }

    fallback_names = {
        "transPole_path": [
            "cGIS_TransPole_HFRA.csv",
            "TransPole_HFRA_Districts_FIMOHGrid_final.csv",
            "TransPole_HFRA_Districts_FIMOHGrid_final_WORKGRIDS_20260801.csv",
        ],
        "tower_path": [
            "cGIS_Tower_HFRA.csv",
            "Tower_HFRA_Districts_FIMOHGrid_final.csv",
            "Tower_HFRA_Districts_FIMOHGrid_final_WORKGRIDS_20260801.csv",
        ],
        "pole_path": [
            "cGIS_Pole_HFRA.csv",
            "Pole_HFRA_Districts_FIMOHGrid_final.csv",
            "Pole_HFRA_Districts_FIMOHGrid_final_WORKGRIDS_20260801.csv",
        ],
    }

    env_overrides = {
        "transPole_path": os.getenv("SCE_MAP3D_TRANSPOLE_PATH"),
        "tower_path": os.getenv("SCE_MAP3D_TOWER_PATH"),
        "pole_path": os.getenv("SCE_MAP3D_POLE_PATH"),
    }

    resolved: dict[str, Path] = {}
    for key, default_file in default_files.items():
        configured_value = local_inputs.get(key) or env_overrides.get(key) or default_file
        candidate_names = [configured_value] + fallback_names.get(key, [])

        selected = None
        for name in candidate_names:
            candidate = Path(name)
            if not candidate.is_absolute():
                candidate = base_dir / candidate

            if candidate.exists():
                selected = candidate
                break

            if candidate.suffix == "":
                for suffix in (".csv", ".xlsx", ".xls"):
                    alt = candidate.with_suffix(suffix)
                    if alt.exists():
                        selected = alt
                        break
                if selected is not None:
                    break

        if selected is None:
            selected = Path(configured_value)
            if not selected.is_absolute():
                selected = base_dir / selected

        resolved[key] = selected

    return resolved


def _get_secret(env_name: str | None, secret_label: str, service_name: str | None, account_name: str | None) -> str:
    if env_name:
        env_value = os.getenv(env_name)
        if env_value:
            return env_value

    if service_name and account_name:
        try:
            import keyring  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                f"{secret_label} is not available in env var '{env_name}'. "
                "Install keyring or set the environment variable."
            ) from exc

        keyring_secret = keyring.get_password(service_name, account_name)
        if keyring_secret:
            return keyring_secret

    raise RuntimeError(
        f"{secret_label} not found. Set {env_name} or save keyring secret "
        f"for service='{service_name}' account='{account_name}'."
    )


def read_hana_query(hana_cfg: dict, query: str) -> pd.DataFrame:
    """Connect to HANA and execute the configured query."""
    require_keys(
        hana_cfg,
        ["host", "port", "user"],
        "hana",
    )

    password_env = hana_cfg.get("password_env")
    password = _get_secret(
        env_name=password_env,
        secret_label="HANA password",
        service_name=hana_cfg.get("password_service"),
        account_name=hana_cfg.get("password_account"),
    )

    connect_kwargs = {
        "address": hana_cfg["host"],
        "port": int(hana_cfg["port"]),
        "user": hana_cfg["user"],
        "password": password,
    }

    host = str(hana_cfg["host"])
    port = int(hana_cfg["port"])
    try:
        socket.getaddrinfo(host, port)
    except socket.gaierror as exc:
        raise RuntimeError(
            f"HANA host '{host}' cannot be resolved by DNS from this machine. "
            "Connect to the corporate network/VPN and verify DNS, or update hana.host in config.yaml."
        ) from exc

    try:
        conn = dbapi.connect(**connect_kwargs)
    except dbapi.Error as exc:
        raise RuntimeError(
            f"Failed to connect to HANA at {host}:{port}. "
            "If this is a scheduled run, verify the task runs under a user context with network/VPN access."
        ) from exc
    try:
        cursor = conn.cursor()
        try:
            cursor.execute(query)
            rows = cursor.fetchall()
            columns = [d[0] for d in cursor.description]
        finally:
            cursor.close()
    finally:
        conn.close()

    return pd.DataFrame(rows, columns=columns)
def add_map3d_flags(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add flag columns to Map3D files.
    Currently adds only Duplicate_Flag for this phase of the project.
    """
    if "Duplicate_Flag" not in df.columns:
        df["Duplicate_Flag"] = ""
    
    return df


def add_sap_flags(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add all required flag columns to SAP/HANA FLOC data.
    
    Adds 11 columns:
    - Duplicate_Flag: flag SAP duplicates
    - Scope_Flag: flag out-of-scope equipment types
    - cGIS_Exist_Flag: flag if Map3D structure exists for this FLOC
    - Source: flag if SAP lat/long is used for HFRA designation
    - New_HFRA: correct HFRA designation from Map3D data
    - Discrepancy_Category: categorizes HFRA mismatch (1a-5a or 1b-6b)
    - Last_Update_Status: FLOC's previous discrepancy status
    - cGIS_lat: Map3D latitude for this FLOC (root cause analysis)
    - cGIS_long: Map3D longitude for this FLOC (root cause analysis)
    - Last_update_SAP_lat: FLOC's previous latitude
    - Last_update_SAP_long: FLOC's previous longitude
    """
    sap_flag_cols = [
        "Duplicate_Flag",
        "Scope_Flag",
        "cGIS_Exist_Flag",
        "Source",
        "New_HFRA",
        "Discrepancy_Category",
        "Last_Update_Status",
        "cGIS_lat",
        "cGIS_long",
        "Last_update_SAP_lat",
        "Last_update_SAP_long",
    ]
    
    for col in sap_flag_cols:
        if col not in df.columns:
            df[col] = ""
    
    return df


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    config_path = base_dir / "config.yaml"
    config = load_config(config_path)

    print("Loading Map3D HFRA data and HANA query results...")

    output_cfg = config.get("output", {})
    require_keys(output_cfg, ["local_output_dir", "map3d_files", "sap_file"], "output")
    
    # Get output filenames from config
    map3d_filenames = output_cfg.get("map3d_files", {})
    sap_filename = output_cfg.get("sap_file", "SAP_CRTE_FLOC_flagged.csv")

    # Resolve and validate input paths for Map3D files
    input_paths = resolve_local_input_paths(config)
    validate_input_paths(input_paths)

    # Setup output directory
    output_root = Path(output_cfg.get("local_output_dir") or base_dir)
    output_dir = output_root
    output_dir.mkdir(parents=True, exist_ok=True)

    # ==================== LOAD AND PROCESS MAP3D FILES ====================
    print(f"\nLoading Map3D files from: {input_paths['pole_path'].parent}")
    
    # Load each Map3D source separately
    trans_pole_df = pd.read_csv(input_paths["transPole_path"], low_memory=False)
    tower_df = pd.read_csv(input_paths["tower_path"], low_memory=False)
    pole_df = pd.read_csv(input_paths["pole_path"], low_memory=False)

    print(f"Loaded TransPole rows: {len(trans_pole_df):,}")
    print(f"Loaded Tower rows: {len(tower_df):,}")
    print(f"Loaded Pole rows: {len(pole_df):,}")

    # Add Duplicate_Flag to each Map3D source
    trans_pole_df = add_map3d_flags(trans_pole_df)
    tower_df = add_map3d_flags(tower_df)
    pole_df = add_map3d_flags(pole_df)

    # Export each Map3D source separately using filenames from config
    trans_pole_output = build_output_path(output_dir, map3d_filenames.get("transPole", "cGIS_TransPole_HFRA.csv"))
    trans_pole_df.to_csv(trans_pole_output, index=False)
    print(f"\nTransPole output: {trans_pole_output}")

    tower_output = build_output_path(output_dir, map3d_filenames.get("tower", "cGIS_Tower_HFRA.csv"))
    tower_df.to_csv(tower_output, index=False)
    print(f"Tower output: {tower_output}")

    pole_output = build_output_path(output_dir, map3d_filenames.get("pole", "cGIS_Pole_HFRA.csv"))
    pole_df.to_csv(pole_output, index=False)
    print(f"Pole output: {pole_output}")

    # ==================== LOAD AND PROCESS HANA DATA ====================
    # Query HANA if configured
    hana_config = config.get("hana", {})
    hana_query = hana_config.get("query", "").strip()
    
    if hana_config and hana_query:
        print("\nQuerying HANA for SAP FLOC data...")
        try:
            hana_df = read_hana_query(hana_config, hana_query)
            print(f"HANA query returned {len(hana_df):,} rows")
            
            # Add all 11 SAP flag columns
            hana_df = add_sap_flags(hana_df)
            
            # Export HANA data to CSV using filename from config
            hana_output = build_output_path(output_dir, sap_filename)
            hana_df.to_csv(hana_output, index=False)
            print(f"SAP FLOC output: {hana_output}")
            print(f"\nAll flag columns added to SAP data:")
            print(f"  - Duplicate_Flag")
            print(f"  - Scope_Flag")
            print(f"  - cGIS_Exist_Flag")
            print(f"  - Source")
            print(f"  - New_HFRA")
            print(f"  - Discrepancy_Category")
            print(f"  - Last_Update_Status")
            print(f"  - cGIS_lat / cGIS_long")
            print(f"  - Last_update_SAP_lat / Last_update_SAP_long")
            
        except Exception as e:
            print(f"Warning: HANA query failed: {e}")
    else:
        print("\nNo HANA query configured in config.yaml")
    
    print("\nProcess complete!")



if __name__ == "__main__":
    main()
