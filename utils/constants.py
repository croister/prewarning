import wx

from utils.app_dirs import current_app_dirs, prepare_app_dirs

# The directories of the running copy; see utils.app_dirs.
APP_DIRS = current_app_dirs()

# Create the writable directories, and on the first start of an installed copy
# copy the default settings and sounds. This runs on import, because modules
# watch and read these directories as soon as they are imported.
prepare_app_dirs(APP_DIRS)

# Read-only application resources (code, translations, bundled defaults)
APPLICATION_DIR = APP_DIRS.application_dir

# The directory where the configuration files are located
CONFIGURATION_DIR = APP_DIRS.configuration_dir

# The directory where the runtime state files are located
DATA_DIR = APP_DIRS.data_dir

# The directory where the log files are located
LOG_DIR = APP_DIRS.log_dir

# The directory where the sounds and voices are located
SOUNDS_DIR = APP_DIRS.sounds_dir

# Where file dialogs start
DEFAULT_FILE_DIR = APP_DIRS.default_file_dir

# -- Punch dict keys -----------------------------------------------------------
# Keys used in the punch dict passed between punch sources, start list sources,
# and the main application.

PUNCH_KEY_ID = "id"
PUNCH_KEY_CONTROL_CODE = "controlCode"
PUNCH_KEY_CARD_NUMBER = "cardNumber"
PUNCH_KEY_PASSED_TIME = "passedTime"
PUNCH_KEY_BIB_NUMBER = "bibNumber"
PUNCH_KEY_RELAY_LEG = "relayLeg"
PUNCH_KEY_COUNTRY = "country"
PUNCH_KEY_IS_LAST_LEG = "isLastLeg"

# Valid values for fetch interval config options (1-120 seconds)
FETCH_INTERVAL_VALID_VALUES = list(range(1, 121))

# The file extension used for audio files
AUDIO_EXTENSION = ".mp3"

# The default ding sound file name
DING_FILENAME = f"ding{AUDIO_EXTENSION}"

# The file name for the Testing onem two, three sound
TESTING_FILENAME = f"Testing{AUDIO_EXTENSION}"

# -- Health status colours -----------------------------------------------------
# Used by the main window health indicator and the control window.

COLOUR_OK = wx.Colour(0, 180, 0)
COLOUR_OK_TEXT = wx.Colour(0, 140, 0)
COLOUR_WARNING = wx.Colour(220, 160, 0)
COLOUR_ERROR = wx.Colour(220, 0, 0)
