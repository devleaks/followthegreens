# Global constants
#
import os
import logging
from enum import Enum, StrEnum, IntEnum
from typing import Any

# ################################
#
# PLEASE DO NOT CHANGE ANY INTERNAL CONSTANT
# Use the ftgprefs.toml file to set preferences
#
#
#
# ################################
# FTG INTERNALS
#
# PLEASE DO NOT CHANGE THESE INTERNAL CONSTANT
#
# TAXIWAY NETWORK
#
# X-Plane APT files constants and keywords
#
FTG_PLUGIN_ROOT_PATH = "XPPython3/followthegreens/"

IMPERIAL_UNITS = False  # only for US or Lybia


class FTG_STATUS(StrEnum):
    NEW = "NEW"  # ftg just created
    START = "START"  # starting..
    INITIALIZED = "INITIALIZED"  # ftg initialized (preferences, etc.)
    READY = "READY"  # ready to be used

    AIRCRAFT = "AIRCRAFT"  # has aircraft
    AIRPORT = "AIRPORT"  # has airport info
    DESTINATION = "DESTINATION"  # has destination, destination is valid
    ROUTE = "ROUTE"  # has route from aircraft to destination
    GREENS = "GREENS"  # greens read
    FINISHED = "FINISHED"  # guidance terminated (all segements lit), but FtG still runs rabbit and shows lights

    ACTIVE = "ACTIVE"  # greens displayed, rabbit active if any
    INACTIVE = "INACTIVE"  # rabbit terminated
    TERMINATED = "TERMINATED"  # ftg terminated

    ENABLED = "ENABLED"  # PI
    DISABLED = "DISABLED"  # PI

    DELETED = "DELETED"  # ftg terminated


class FTG_FSM(StrEnum):
    INITIALIZED = "INIT"
    DESTNATION = "DESTNATION"
    RUNNING = "RUNNING"
    WAIT_CLR = "WAIT FOR CLEARANCE"
    WAIT_END = "WAIT END"


class NODE_TYPE(StrEnum):
    BOTH = "both"
    DESTNATION = "dest"
    DEPART = "init"
    JUNCTION = "junc"


class TAXIWAY_DIRECTION(StrEnum):
    ONEWAY = "oneway"
    TWOWAY = "twoway"
    INNER = "inner"
    OUTER = "outer"
    BOTH = "both"


class TAXIWAY_TYPE(StrEnum):
    TAXIWAY = "taxiway"
    RUNWAY = "runway"
    BOTH = "both"
    ROAD = "road"


class TAXIWAY_ACTIVE(StrEnum):
    DEPARTURE = "departure"
    ARRIVAL = "arrival"
    ILS = "ils"


# ################################
# X-PLANE Interface
#
# Menu entry texts
FTG_MENU = "Follow the greens..."
FTC_MENU = "Follow the car..."
STW_MENU = None  # "Show taxiways"  # if None, do not show menu entry for Show Taxiways
# mainly used for debugging. Equivalent to Developer Menu->Show airways.

# Commands: Path and description
FTG_COMMAND = FTG_PLUGIN_ROOT_PATH + "main_windown_toggle"
FTG_COMMAND_DESC = "Open or close Follow the greens window"
FTC_COMMAND = FTG_PLUGIN_ROOT_PATH + "main_windown_toggle_car"
FTC_COMMAND_DESC = "Open or close Follow the car window"

FTG_HUD = FTG_PLUGIN_ROOT_PATH + "taxihud"  # set it to None to not show hud
FTG_HUD_DESC = "Show or hide Follow the greens hud"

FTG_CLEARANCE_COMMAND = FTG_PLUGIN_ROOT_PATH + "send_clearance_ok"
FTG_CLEARANCE_COMMAND_DESC = "Clears next stop bar on greens"

FTG_CANCEL_COMMAND = FTG_PLUGIN_ROOT_PATH + "send_cancel"
FTG_CANCEL_COMMAND_DESC = "Cancel Follow the greens"

FTG_OK_COMMAND = FTG_PLUGIN_ROOT_PATH + "send_ok"
FTG_OK_COMMAND_DESC = "Send OK to Follow the greens"

FTG_NEWGREENS_COMMAND = FTG_PLUGIN_ROOT_PATH + "new_greens"
FTG_NEWGREENS_COMMAND_DESC = "New greens"

STW_COMMAND = FTG_PLUGIN_ROOT_PATH + "highlight_taxiways_toggle"
STW_COMMAND_DESC = "Show / hide taxiway network"

FTG_SPEED_COMMAND = FTG_PLUGIN_ROOT_PATH + "speed_"  # + FTP_SPEED
FTG_SPEED_COMMAND_DESC = "Set Follow the Greens rabbit to "  # + FTP_SPEED

FTG_BOOKMARK_COMMAND = FTG_PLUGIN_ROOT_PATH + "bookmark"
FTG_BOOKMARK_COMMAND_DESC = "Log UTC timestamp in log file"

# Data Accessor
FTG_IS_RUNNING = FTG_PLUGIN_ROOT_PATH + "is_running"
FTG_IS_HOLDING = FTG_PLUGIN_ROOT_PATH + "is_holding"  # this is for the next stop, it is set for the *next* stop after clearing a stop
FTG_INDICATOR = FTG_PLUGIN_ROOT_PATH + "indicator"  # int, 0=follow me, 1=stop, 2=turn right, 3=turn left


# X-PLANE Runway Lights Datarefs
class AMBIANT_RWY_LIGHT(StrEnum):
    OFF = "off"
    LOW = "lo"
    MEDIUM = "med"
    MED = "med"
    HIGH = "hi"


AMBIANT_RWY_LIGHT_CMDROOT = "sim/operation/rwy_lights_"  # + AMBIANT_RWY_LIGHT
AMBIANT_RWY_LIGHT_VALUE = "sim/graphics/scenery/airport_light_level"
AIRPORTLIGHT_ON = "sim/graphics/scenery/airport_lights_on"

# Preferences
RUNWAY_LIGHT_LEVEL_WHILE_FTG = AMBIANT_RWY_LIGHT.LOW


# ################################
# FTG USER INTERFACE
#
# Main UI Window display and position
#
MAINWINDOW_AUTOHIDE = True  # If false, main UI window will always remain visible.
MAINWINDOW_DISPLAY_TIME = 30  # If above true, main UI window will disappear after that amount seconds of inactivity

# you may carefully adjust those:
WINDOW_LEFT_TOP = [100, 600]

# Reference point is top left corner of HUD.
# First number is distance of reference point from left of screen,
# Second number is distance of reference point is distance from bottom of screen.
# Second number must be larger than 15 * number of lines of text
HUD_POSITION = [220, 90]
HUD_COLORS = (0.0, 1.0, 0.0)  # default to greens, of course

SHOW_CLEARANCE_POPUP = True


# AIRPORT/AERONAUTICAL CONSTANTS
#
# ICAO Annex 14 - Aerodrome Reference Code Element 2, Table 1-1
# (Aeroplane Wingspan; Outer Main Gear Wheel Span)
# Code A - < 15m (49.2'); <4.5m (14.8')
# Code B - 15m (49.2') - <24m (78.7'); 4.5m (14.8') - <6m (19.7')
# Code C - 24m (78.7') - <36m (118.1'); 6m (19.7') - <9m (29.5')
# Code D - 36m (118.1') - <52m (170.6'); 9m (29.5') - <14m (45.9')
# Code E - 52m (170.6') - <65m (213.3'); 9m (29.5') - <14m (45.9')
# Code F - 65m (213.3') - <80m (262.5'); 14m (45.9') - <16m (52.5')
#
# X  WheelBase  WingSpan Example
# A 4.5m  15m Learjet 45, Baron etc, DC2 Beaver
# B 6m  24m DHC6 Twotter,
# C 9m  36m 737 NG / 737 , Q400, 300 ATR 72, A320 / E jet / Q400,300, F50
# D 14m 52m
# E 14m 65m Boeing 747 to 400 / A330/ 340 , 787-8 (DL)
# F 16m 80m 747_800, airbus
#
# X-Plane World Editor values
# ---------------------------
# Size     Wingspan     Examples
# A        < 15m        C172, B58
# B        < 24m        King Air C90
# C        < 36m        B737, A320, MD-80
# D        < 52m        B767, A310, MD-10
# E        < 65m        B777, B747, A340
# F        < 80m        A380
#
# Aicraft type/class (size) is used to estimate minimal taxiway width
#
class TAXIWAY_WIDTH_CODE(Enum):  # Half width of taxiway in meters
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"


class TAXIWAY_WIDTH(Enum):  # Half width of taxiway in meters
    A = 4  # 7.5m
    B = 6  # 10.5m
    C = 8  # 15m or 18m
    D = 9  # 18m or 23m
    E = 12  # 23m
    F = 15  # 30m


# ROUTING
class ROUTING_ALGORITHMS(StrEnum):
    DIJKSTRA = "dijkstra"
    ASTAR = "astar"


ROUTING_ALGORITHM = ROUTING_ALGORITHMS.ASTAR  # astar, dijkstra (default)
RESPECT_CONSTRAINTS = True  # set to True at your own risk
SAY_ROUTE = True  # Print route on pop up display and speak it orally.
LEVEL4 = 0  # ASMGCS LEVEL 4 Compliance steps (highly experimental, DO NOT CHANGE.)

AIRPORT_TOO_FAR = 5000  # meters

# GeoJSON FtG Properties
# Attempt to normalize them...
class FTGJSON(StrEnum):
    INDEX = "index"
    NAME = "name"
    DISTANCE = "dist"
    TOTAL_DISTANCE = "total"
    DISTANCE_BEFORE_TURN = "dist-before-turn"
    # VERTICES
    VID = "vid"  # vertex id
    USE = "use"
    USAGE = "use"
    USAGE2 = "usage"
    # LIGHTS
    LIGHT = "light-type"
    LS_INDEX = "lightStringIndex"
    LB_INDEX = "lightBarIndex"


# Also:
# "edgeIndex"
# "distFromEdgeStart"
# "distToEdgeEnd"
# "lightIndex"
# "turn"
# "remaining"
# "remaining_time"
# "tobrake"
# "tobrake_index"
# "taxiway-width"


# ################################
# INTERNALS CONTROL
# of aircraft movements
#
class AIRPORT(Enum):
    USE_THRESHOLD = "USE_THRESHOLD"
    DISTANCE_BETWEEN_GREEN_LIGHTS = "DISTANCE_BETWEEN_GREEN_LIGHTS"
    DISTANCE_BETWEEN_STOPLIGHTS = "DISTANCE_BETWEEN_STOPLIGHTS"
    DISTANCE_BETWEEN_LIGHTS = "DISTANCE_BETWEEN_LIGHTS"
    ADD_LIGHT_AT_VERTEX = "ADD_LIGHT_AT_VERTEX"
    ADD_LIGHT_AT_LAST_VERTEX = "ADD_LIGHT_AT_LAST_VERTEX"
    LEAD_OFF_RUNWAY_DISTANCE = "LEAD_OFF_RUNWAY_DISTANCE"


class MOVEMENT(StrEnum):
    ARRIVAL = "arrival"
    DEPARTURE = "departure"


RUNWAY_BUFFER_WIDTH = 100  # meters. When no runway surface available, imaging a runway that wide

DISTANCE_TO_RAMPS = 100  # meters, if closer that this to a ramp, assume departure, otherwise, assume arrival
TOO_FAR = 500  # meters, if further than this from a taxiway, does not kick in.
WARNING_DISTANCE = 150  # When getting close to a STOP BAR, show main window.
DRIFTING_LIMIT = 5  # times DISTANCE_BETWEEN_GREEN_LIGHTS, after this limit, we consider data unreliable.
DRIFTING_DISTANCE = 200  # When drifting away from "closest" light, after this distance, we send a warning

PLANE_MONITOR_DURATION = 3  # sec, flight loop to monitor plane movements. No need to rush. Mainly turns lights off behind plane.

AIRCRAFT_MIN_SPEED = 2.0  # m/s, aircraft minimum movement detection
AIRCRAFT_MIN_DIST = 20  # m, aircraft minimum movement detection


# ################################
# FTG LIGHTS
#
DISTANCE_BETWEEN_GREEN_LIGHTS = 16  # meters, distance between lights on ground. I *think* that the standard for taxi center line lights is 60 meters.
DISTANCE_BETWEEN_STOPLIGHTS = 2  # meters, distance between red stop lights on the ground. Should be small, like 2 meters
DISTANCE_BETWEEN_LIGHTS = 32  # meters, when showing all taxiways. This can build numerous lights! Use 40-80m range.

ADD_LIGHT_AT_VERTEX = False  # Add a light at each taxiway network vertex on the path, artificial, but useful for apt designers
ADD_LIGHT_AT_LAST_VERTEX = False  # Add a light at the last vertex, even if it is closer than DISTANCE_BETWEEN_GREEN_LIGHTS

LEAD_OFF_RUNWAY_DISTANCE = 160  # meters, will determine number of alterning green/amber lights after leaving the runway

MIN_SEGMENTS_BEFORE_HOLD = 3  # on arrival, number of segments to travel before getting potential stop bar


# ################################
# RABBIT
#
# Aircraft preferences for FtG
class AIRCRAFT(Enum):
    AIRCRAFTS = "AIRCRAFTS"
    TAXI_SPEED = "TAXI_SPEED"
    BRAKING_DISTANCE = "BRAKING_DISTANCE"
    WARNING_DISTANCE = "WARNING_DISTANCE"
    RABBIT = "RABBIT"
    AVG_LENGTH = "AVG_LENGTH"
    VISUAL_RANGE = "VISUAL_RANGE"  # RANGE, and LIMITS


# Aircraft preferences for rabbit
class RABBIT(Enum):
    LENGTH = "RABBIT_LENGTH"
    LIGHTS_AHEAD = "LIGHTS_AHEAD"
    SPEED = "RABBIT_SPEED"


class RABBIT_MODE(StrEnum):
    SLOWEST = "slowest"
    SLOWER = "slower"
    MED = "med"
    FASTER = "faster"
    FASTEST = "fastest"


class TAXI_SPEED(Enum):  # in m/s
    FAST = "FAST"
    MED = "MED"
    SLOW = "SLOW"
    CAUTION = "CAUTION"
    TURN = "TURN"


class INDICATOR(IntEnum):
    FOLLOW_ME = 0
    STOP = 1
    RIGHT = 2
    LEFT = 3
    SLOW = 4
    EMPTY = 5


# These are global default values, only used if no other value if found.
LIGHTS_AHEAD = 0  # Number of lights in front of rabbit. If 0, lights all lights up to next stopbar or destination.
RABBIT_LENGTH = 12  # number of lights that blink in front of aircraft
RABBIT_SPEED = -10  # pulse progression speed for rabbit (negative values are # of frames)

# Rabbit length and speed variation for each indication
# Base length and speed depends on airport/aircraft
FTG_SPEED_PARAMS = {  # [#lights_in_rabbit(int), #secs_for_one_light(float)]
    RABBIT_MODE.FASTEST: [2, 0.3, 4],  # accelerate (long and fast)
    RABBIT_MODE.FASTER: [1, 0.6, 6],  # go faster (same length, faster)
    RABBIT_MODE.MED: [1, 1, 8],  # normal
    RABBIT_MODE.SLOWER: [1, 2, 11],  # slow down (same length, slower)
    RABBIT_MODE.SLOWEST: [0.5, 1.5, 14],  # slow down (short and slow)
}


# ################################
# LIGHTS
#
class LIGHT_TYPE(StrEnum):  # DO NOT CHANGE
    OFF = "OFF"
    FIRST = "FIRST"
    TAXIWAY = "TAXIWAY"
    TAXIWAY_ALT = "TAXIWAY_ALT"
    STOP = "STOP"
    WARNING = "WARNING"
    LAST = "LAST"
    VERTEX = "VERTEX"
    DEFAULT = "DEFAULT"
    ACTIVE = "ACTIVE"
    RUNWAY_GUARD = "RUNWAY_GUARD"  # runway entry guard light  (wigwag)
    RUNWAY = "RUNWAY"  # runway alternating green
    RUNWAY_ALT = "RUNWAY_ALT"  # runway alternating yellow
    PULSE = "PULSE"
    # ACTIVE_DEP = "ACTIVE_DEP"  # current edge is active for departure
    # ACTIVE_ARR = "ACTIVE_ARR"
    # ACTIVE_ILS = "ACTIVE_ILS"
    # ONEWAY = "ONEWAY"  # current edge is one way
    # INNER = "INNER"  # current edge is inner only (not both)
    # OUTER = "OUTER"


LIGHT_TYPE_OBJFILES = {
    LIGHT_TYPE.OFF: "off_light.obj",
    LIGHT_TYPE.FIRST: "green.obj",
    LIGHT_TYPE.TAXIWAY: "green.obj",
    LIGHT_TYPE.TAXIWAY_ALT: "green.obj",  # should be unidirectional
    LIGHT_TYPE.STOP: "red.obj",
    LIGHT_TYPE.VERTEX: "green.obj",
    LIGHT_TYPE.WARNING: "amber.obj",
    LIGHT_TYPE.LAST: "green.obj",
    LIGHT_TYPE.DEFAULT: "white.obj",
    LIGHT_TYPE.ACTIVE: "green.obj",
    LIGHT_TYPE.RUNWAY_GUARD: "runway.obj",
    LIGHT_TYPE.RUNWAY: "green.obj",  # taxiway lead-in/out lights, alternating green/amber, should be unidirectional
    LIGHT_TYPE.RUNWAY_ALT: "amber.obj",  # same
    LIGHT_TYPE.PULSE: "pulse.obj",
    # LIGHT_TYPE.ACTIVE_DEP: "green.obj",
    # LIGHT_TYPE.ACTIVE_ARR: "green.obj",
    # LIGHT_TYPE.ACTIVE_ILS: "green.obj",
    # LIGHT_TYPE.ONEWAY: "green.obj",
    # LIGHT_TYPE.INNER: "green.obj",
    # LIGHT_TYPE.OUTER: "green.obj",
}

LIGHT_TYPE_OBJFILES_TAXIWAY = {
    LIGHT_TYPE.OFF: "off_light.obj",
    LIGHT_TYPE.FIRST: "taxi_gg.obj",
    LIGHT_TYPE.TAXIWAY: "taxi_gg.obj",
    LIGHT_TYPE.TAXIWAY_ALT: "taxi_g.obj",  # should be unidirectional
    LIGHT_TYPE.STOP: "taxi_r.obj",
    LIGHT_TYPE.VERTEX: "green.obj",
    LIGHT_TYPE.WARNING: "amber.obj",
    LIGHT_TYPE.LAST: "taxi_gg.obj",
    LIGHT_TYPE.DEFAULT: "white.obj",
    LIGHT_TYPE.ACTIVE: "taxi_gg.obj",
    LIGHT_TYPE.RUNWAY_GUARD: "runway.obj",
    LIGHT_TYPE.RUNWAY: "taxi_g.obj",  # taxiway lead-in/out lights, alternating green/amber, should be unidirectional
    LIGHT_TYPE.RUNWAY_ALT: "taxi_y.obj",  # same
    LIGHT_TYPE.PULSE: "taxiway_pulse.obj",
    # LIGHT_TYPE.ACTIVE_DEP: "green.obj",
    # LIGHT_TYPE.ACTIVE_ARR: "green.obj",
    # LIGHT_TYPE.ACTIVE_ILS: "green.obj",
    # LIGHT_TYPE.ONEWAY: "green.obj",
    # LIGHT_TYPE.INNER: "green.obj",
    # LIGHT_TYPE.OUTER: "green.obj",
}

# ################################
# LIST OF INTERNAL CONSTANTS
#
# Values of the following parameters is show on debug
INTERNAL_CONSTANTS = [
    "LOGGING_LEVEL",
    "RESPECT_CONSTRAINTS",
    "USE_THRESHOLD",
    "RABBIT_SPEED",
    "RABBIT_LENGTH",
    "LIGHTS_AHEAD",
    "DISTANCE_BETWEEN_GREEN_LIGHTS",
    "DISTANCE_BETWEEN_LIGHTS",
    "SAY_ROUTE",
    "DISTANCE_BETWEEN_STOPLIGHTS",
    "DISTANCE_TO_RAMPS",
    "ADD_LIGHT_AT_LAST_VERTEX",
    "ADD_LIGHT_AT_VERTEX",
    "DRIFTING_DISTANCE",
    "DRIFTING_LIMIT",
    #    "FTG_SPEED_PARAMS",
    "LEAD_OFF_RUNWAY_DISTANCE",
    "MIN_SEGMENTS_BEFORE_HOLD",
    "PLANE_MONITOR_DURATION",
    "ROUTING_ALGORITHM",
    "RUNWAY_BUFFER_WIDTH",
    "RUNWAY_LIGHT_LEVEL_WHILE_FTG",
    "TOO_FAR",
    "WARNING_DISTANCE",
    "HUD_POSITION",
    "HUD_COLORS",
    "WINDOW_LEFT_TOP",
    "MAINWINDOW_AUTOHIDE",
    "MAINWINDOW_DISPLAY_TIME",
]

# Values of the following parameters is show on debug
ALL_INTERNAL_CONSTANTS = [
    "ADD_LIGHT_AT_LAST_VERTEX",
    "ADD_LIGHT_AT_VERTEX",
    "AIRPORTLIGHT_ON",
    "AMBIANT_RWY_LIGHT_CMDROOT",
    "AMBIANT_RWY_LIGHT_VALUE",
    "DISTANCE_BETWEEN_GREEN_LIGHTS",
    "DISTANCE_BETWEEN_LIGHTS",
    "DISTANCE_BETWEEN_STOPLIGHTS",
    "DISTANCE_TO_RAMPS",
    "DRIFTING_DISTANCE",
    "DRIFTING_LIMIT",
    "FTG_BOOKMARK_COMMAND",
    "FTG_BOOKMARK_COMMAND_DESC",
    "FTG_CANCEL_COMMAND",
    "FTG_CANCEL_COMMAND_DESC",
    "FTG_CLEARANCE_COMMAND",
    "FTG_CLEARANCE_COMMAND_DESC",
    "FTG_COMMAND",
    "FTG_COMMAND_DESC",
    "FTG_IS_HOLDING",
    "FTG_IS_RUNNING",
    "FTG_MENU",
    "FTG_OK_COMMAND",
    "FTG_OK_COMMAND_DESC",
    "FTG_PLUGIN_ROOT_PATH",
    "FTG_SPEED_COMMAND",
    "FTG_SPEED_COMMAND_DESC",
    "FTG_SPEED_PARAMS",
    "LEAD_OFF_RUNWAY_DISTANCE",
    "LIGHT_TYPE_OBJFILES",
    "LIGHTS_AHEAD",
    "LOGGING_LEVEL",
    "WINDOW_LEFT_TOP",
    "MAINWINDOW_AUTOHIDE",
    "MAINWINDOW_DISPLAY_TIME",
    "MIN_SEGMENTS_BEFORE_HOLD",
    "PLANE_MONITOR_DURATION",
    "RABBIT_SPEED",
    "RABBIT_LENGTH",
    "ROUTING_ALGORITHM",
    "RUNWAY_BUFFER_WIDTH",
    "RUNWAY_LIGHT_LEVEL_WHILE_FTG",
    "SAY_ROUTE",
    "STW_COMMAND",
    "STW_COMMAND_DESC",
    "STW_MENU",
    "TOO_FAR",
    "USE_THRESHOLD",
    "RESPECT_CONSTRAINTS",
    "WARNING_DISTANCE",
]


# ################################
# MISCELLANEOUS
#
class ATC(StrEnum):
    NONE = "None"
    DELIVERY = "Delivery"
    GROUND = "Ground"
    TOWER = "Tower"
    TRACON = "Tracon"
    CENTER = "Center"


# ATC greetings: period of day: hours from which to say it
GOOD = {"morning": 4, "day": 9, "afternoon": 12, "evening": 17, "night": 20}  # hour time of day when to use appropriate greeting
# GOOD = {"morning": 4, "day": 6, "afternoon": 9, "evening": 12, "night": 17}  # special US :-D


def get_global(name: str, preferences: dict = {}) -> Any:
    # most globals are defined defined above...
    # if name not in preferences:
    #     logger.debug(f"name {name} not in preferences, using global {globals().get(name)}")
    return preferences.get(name, globals().get(name))


def get_global_with_default(name: str, preferences: dict = {}, default: Any = None) -> Any:
    # Returns default if no global found
    return preferences.get(name, globals().get(name, default))


def minsec(t: float) -> str:
    # format min:sec
    a = int(t)
    return f"{int(a/60)}:{a%60:02d}"


# ################################
# LOGGING
#
# LOGDIRNAME = os.path.join(".", "Output", "logs", "followthegreens")  # relative to X-Plane "root/home" folder, needs to be created first
# if not os.path.exists(LOGDIRNAME):
#     os.makedirs(LOGDIRNAME, exist_ok=True)
LOGFILENAME = "ftg_log.txt"

def new_log() -> str:
    f = os.path.join(os.path.dirname(__file__), "..", LOGFILENAME)
    if os.path.exists(f):
        i = 0
        n = os.path.join(os.path.dirname(__file__), "..", f"ftg_log{i}.txt")
        while(os.path.exists(n)):
            i += 1
            n = os.path.join(os.path.dirname(__file__), "..", f"ftg_log{i}.txt")
        os.rename(f, n)
    return f

LOGGING_LEVEL = logging.INFO  # can be modified by preference
logging.basicConfig(
    level=LOGGING_LEVEL,
    format="%(levelname)s %(asctime)s %(filename)s:%(funcName)s:%(lineno)d: %(message)s",
    handlers=[
        logging.FileHandler(new_log()),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("FtG")


class Status:
    def __init__(self, status: bool, message: str) -> None:
        self.status = status
        self.message = message


class NoError(Status):
    def __init__(self, info: str) -> None:
        Status.__init__(self, status=True, message=info)


class Error(Status):
    def __init__(self, message: str) -> None:
        Status.__init__(self, status=False, message=message)
