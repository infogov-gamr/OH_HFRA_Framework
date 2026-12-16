# OH HFRA Framework

This project **prepares** OH HFRA deliverables from three Map3D/cGIS input files and, when configured, retrieves SAP CRTE functional-location data from HANA. It writes flagged CSV files to the configured output folder.

## What This Project Requires

On a new Windows computer, obtain a copy of this project folder containing:

```text
OH_HFRA_FrameWork.py
config.yaml
setup_secrets.py
README.md
```

You will also need:

- Access to Steven Jones shared OneDrive folders for input and output.
- [Deliv_Current - OneDrive](https://edisonintl-my.sharepoint.com/:f:/r/personal/steven_jones_sce_com/Documents/MAP%203D%20Data/Deliv_Current?d=w4e615a37db95453e9142642f67575cbf&csf=1&web=1&e=8HHaty) for Map3D input files.
- [OH Child Floc Automation - OneDrive](https://edisonintl-my.sharepoint.com/shared?listurl=https%3A%2F%2Fedisonintl%2Dmy%2Esharepoint%2Ecom%2Fpersonal%2Fsteven%5Fjones%5Fsce%5Fcom%2FDocuments&e=5%3A3a456c3fb09d4b52b6c78fa338e9d887&sharingv2=true&fromShare=true&at=9&id=%2Fpersonal%2Fsteven%5Fjones%5Fsce%5Fcom%2FDocuments%2FHFRA%20Project%2FOH%5FChild%5FFloc%5FAutomation&FolderCTID=0x012000539C13F32628634DBB1A13AAC10E6B37) for output files.
- Access to the SCE network or VPN when creating the SAP/HANA output.
- Your own authorized HANA username and password if you need the SAP/HANA output.

## OneDrive Access and Sync Requirements

1. Ask Steven Jones for permission to both OneDrive folders above.
2. In OneDrive web, click Add shortcut to My files for each folder.
3. In File Explorer, open each synced folder, right-click it, and select Always keep on this device.
4. Use those local synced folder paths in config.yaml.

If the Deliv_Current location changes because current files are moved, ask Steven Jones for the new location and update local_inputs.base_dir.

## First-Time Setup on a New Computer

Open PowerShell in the project folder, then create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the required Python packages:

```powershell
python -m pip install --upgrade pip
python -m pip install pandas PyYAML hdbcli keyring
```

## Configure `config.yaml`

Open `config.yaml` and update the values below for your computer. Use forward slashes (`/`) in paths, as shown.

### Map3D/cGIS Input Folder

The Map3D/cGIS source files are stored in Steven Jones's shared OneDrive folder: [Deliv_Current](https://edisonintl-my.sharepoint.com/:f:/r/personal/steven_jones_sce_com/Documents/MAP%203D%20Data/Deliv_Current?d=w4e615a37db95453e9142642f67575cbf&csf=1&web=1&e=8HHaty). New users must ask Steven Jones for access before they can use these files. Sync or download the folder to a local location that you can access.

The source folder may change when current files are moved to a new location. When that happens, request the updated location from Steven Jones and update `local_inputs.base_dir` in `config.yaml` to match the new local synced or downloaded folder.

Set local_inputs.base_dir to the folder that contains all three required CSV files.
Alternatively, set the `SCE_MAP3D_INPUT_BASE_DIR` environment variable to that folder. If neither is configured, the program checks the project folder instead of assuming another user's OneDrive path.

You do not need to set individual input file names in YAML unless your local file names are different from the defaults below:

```yaml
local_inputs:
  base_dir: "C:/Users/<your-user>/OneDrive - Southern California Edison/<your-input-folder>"
  # Optional only when names are different:
  # transPole_path: "cGIS_TransPole_HFRA.csv"
  # tower_path: "cGIS_Tower_HFRA.csv"
  # pole_path: "cGIS_Pole_HFRA.csv"
```

How this works:

- If filename overrides are not provided, the script automatically looks for cGIS_TransPole_HFRA.csv, cGIS_Tower_HFRA.csv, and cGIS_Pole_HFRA.csv.
- If your source files are named differently, set transPole_path, tower_path, and pole_path to match your names.
- The script also supports older fallback names for compatibility.

### Output Folder

Set output.local_output_dir to your local synced OH Child Floc Automation folder. The folder is created automatically if it does not exist.

```yaml
output:
  local_output_dir: "C:/Users/<your-user>/OneDrive - Southern California Edison/Steven Jones's files - OH_Child_Floc_Automation"
```

The map3d_files and sap_file settings control output names. The three flagged Map3D outputs are named cGIS_TransPole_HFRA.csv, cGIS_Tower_HFRA.csv, and cGIS_Pole_HFRA.csv. The HFRA name indicates that the output includes the added Duplicate_Flag column; `_flagged` is not added to the filename.

### HANA Connection

To create the SAP CRTE FLOC output, update `hana.user` to your authorized HANA username. Keep the existing `host`, `port`, and query unless the data owner provides different values.

```yaml
hana:
  host: "vp55db.sce.com"
  port: 30015
  user: "<your-hana-username>"
  password_env: "HANA_PASSWORD"
  password_service: "HFRA_Phase2"
  password_account: "hana_password"
```

Do not put your HANA password in `config.yaml` or commit it to source control.

## Inputs and Outputs Per Run (at this current stage)

Expected input files every run:

- 3 Map3D/cGIS files from Deliv_Current (TransPole, Tower, Pole)
- Optional HANA source data (queried live if network, permissions, and credentials are valid)

Expected output files every run:

- 3 Map3D flagged output files: cGIS_TransPole_HFRA.csv, cGIS_Tower_HFRA.csv, and cGIS_Pole_HFRA.csv
- 1 SAP flagged output file when HANA query succeeds

Total expected outputs:

- 4 files when HANA succeeds
- 3 files when HANA is unavailable or fails

## Added Columns Reference

Use this as the baseline for what each added column should contain. If a required business rule is not defined yet, the expected value is listed as Unknown.

### Map3D/cGIS Added Columns

| Column         | Added To                       | Expected Value                                                                                       |
| -------------- | ------------------------------ | ---------------------------------------------------------------------------------------------------- |
| Duplicate_Flag | TransPole, Tower, Pole outputs | Blank by default; populated by downstream duplicate review logic (Unknown exact rule in this script) |

### SAP Added Columns

| Column               | Expected Value                                                                                              |
| -------------------- | ----------------------------------------------------------------------------------------------------------- |
| Duplicate_Flag       | Blank by default; populate when duplicate SAP FLOC is identified (Unknown exact rule in this script)        |
| Scope_Flag           | Blank by default; populate for out-of-scope equipment types (Unknown exact rule in this script)             |
| cGIS_Exist_Flag      | Blank by default; populate based on Map3D existence check (Unknown exact rule in this script)               |
| Source               | Blank by default; populate with data source used for HFRA determination (Unknown exact rule in this script) |
| New_HFRA             | Blank by default; populate with corrected HFRA value (Unknown exact rule in this script)                    |
| Discrepancy_Category | Blank by default; populate with mismatch category code (Unknown exact rule in this script)                  |
| Last_Update_Status   | Blank by default; populate from previous discrepancy tracking status (Unknown exact rule in this script)    |
| cGIS_lat             | Blank by default; populate with matched Map3D latitude (Unknown exact rule in this script)                  |
| cGIS_long            | Blank by default; populate with matched Map3D longitude (Unknown exact rule in this script)                 |
| Last_update_SAP_lat  | Blank by default; populate with prior SAP latitude (Unknown exact rule in this script)                      |
| Last_update_SAP_long | Blank by default; populate with prior SAP longitude (Unknown exact rule in this script)                     |

## Store Your HANA Password

Connect to the SCE network or VPN, activate the virtual environment, and run this once:

```powershell
python setup_secrets.py
```

Enter your HANA password when prompted. The password is saved in Windows Credential Manager under service `HFRA_Phase2` and account `hana_password`; it is not written to `config.yaml`.

Alternatively, set the `HANA_PASSWORD` environment variable before running the program. An environment variable takes precedence over the Credential Manager value.

## Run the Framework

From the project folder, with the virtual environment activated:

```powershell
python OH_HFRA_FrameWork.py
```

The program:

1. Validates and reads the TransPole, Tower, and Pole cGIS files.
2. Adds `Duplicate_Flag` to each Map3D/cGIS output.
3. Queries HANA, if the `hana.query` setting is present and the connection succeeds.
4. Adds the SAP flag columns and writes all output CSV files to `output.local_output_dir`.

If HANA is unavailable, the program prints a warning and still produces the three Map3D/cGIS flagged files.

## Common Problems

**Input file not found**

Verify that `local_inputs.base_dir` points to the folder holding the CSV files and that the filenames in `config.yaml` exactly match the files on disk.

**`No module named ...`**

Activate `.venv` and rerun the package-install command from the first-time setup section.

**HANA host cannot be resolved or connection fails**

Connect to the SCE network/VPN, confirm that your HANA username is set in `config.yaml`, and confirm that `setup_secrets.py` has stored your current password. Access permissions and network connectivity are required for the SAP output.

**No SAP output file is created**

Review the HANA warning printed by the program. The three Map3D/cGIS outputs are generated independently of HANA, so a HANA error does not stop those files from being created.
