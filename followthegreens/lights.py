# Light setup utility Class
# Keep track of all lights set for FTG, their status, etc. Manipulate them as well.
#
import math
import os.path
from random import randint
from datetime import datetime, timedelta

from followthegreens.route import SMOOTH_ROUTE

try:
    import xp
except ImportError:
    print("X-Plane not loaded")

from .geo import GEOJSON, FeatureCollection, Point, distance, bearing, destination, convertAngleTo360, pointInPolygon
from .globals import (
    TAXIWAY_DIRECTION,
    logger,
    get_global,
    minsec,
    Error,
    NoError,
    Status,
    AMBIANT_RWY_LIGHT,
    AMBIANT_RWY_LIGHT_VALUE,
    AMBIANT_RWY_LIGHT_CMDROOT,
    DISTANCE_BETWEEN_STOPLIGHTS,
    FTG_SPEED_PARAMS,
    LIGHT_TYPE,
    LIGHT_TYPE_OBJFILES,
    LIGHT_TYPE_OBJFILES_TAXIWAY,
    MOVEMENT,
    RABBIT_MODE,
    TAXIWAY_ACTIVE,
    TAXI_SPEED,
    TAXIWAY_WIDTH,
    TAXIWAY_WIDTH_CODE,
)
from .aircraft import AIRCRAFT_STOPPED_SPEED

HARDCODED_MIN_DISTANCE = 50  # meters
HARDCODED_MIN_TIME = 0.04  # secs
HARDCODED_MIN_RABBIT_LENGTH = 4  # lights

MAX_UPDATE_FREQUENCY = 10  # seconds, rabbit cannot change again more that 10 seconds it changed


class LightType:
    # A light to follow, or a stopbar light
    # Holds a referece to its instance

    DEFAULT_TEXTURE_CODE = 3  # bottom left
    TEXTURES = [
        "0.5  1.0  1.0  0.5",  # 0: TOP RIGHT
        "0.0  1.0  0.5  0.5",  # 1: TOP LEFT
        "0.5  0.5  1.0  0.0",  # 2: BOT RIGHT
        "0.0  0.5  0.5  0.0",  # 3: BOT LEFT
    ]

    LightObjects = {}  # database of light objects {<filename>: <light-object>}

    def __init__(self, name, filename):
        self.name = name
        curr_dir = os.path.dirname(os.path.realpath(__file__))
        self.filename = os.path.abspath(os.path.join(curr_dir, "lights", filename))
        self.obj = None
        if os.path.exists(self.filename):
            if LightType.LightObjects.get(self.filename) is None:
                LightType.LightObjects[self.filename] = xp.loadObject(self.filename)
                logger.debug(f"loadObject {self.name} object {self.filename} loaded")
            else:
                logger.debug(f"loadObject {self.name} object {self.filename} already loaded")
            self.obj = LightType.LightObjects.get(self.filename)
        else:
            logger.debug(f"loadObject {self.name} file {self.filename} not found")

    @property
    def has_obj(self) -> bool:
        return self.obj is not None

    @staticmethod
    def unload():
        to_unload = list(LightType.LightObjects.keys())
        for f in to_unload:
            o = LightType.LightObjects.get(f)
            if o is not None:
                xp.unloadObject(o)
                LightType.LightObjects[f] = None  # just to be sure...
                del LightType.LightObjects[f]
                logger.debug(f"object {f} unloaded")
        LightType.LightObjects = {}

    @staticmethod
    def create(name: str, color: tuple, size: int, intensity: int, texture: int | list | tuple, texture_file: str = "lights.png") -> str:
        """Creates a light object file with content derived from parameters.

        Args:
            name (str): file name of light object
            color (tuple): RGB colors, each value between 0 and 1.
            size (int): relative size of light, 10 to 100.
            intensity (int): number of times the lihgt unit is releated. The more the brighter and the less natural...
            texture| list | tuple ([type]): Texture region code for normal texture file (0, 1, 2 or 3) or formal tuple pointing at texture area in texture file
            texture_file (str): Texture file (default: `"lights.png"`), ideally a PNG file.

        returns:
            str: file name of ligght object
        """
        if name in LIGHT_TYPE_OBJFILES.values():
            logger.warning("cannot overwrite Follow the greens standard object files")
            return name
        curr_dir = os.path.dirname(os.path.realpath(__file__))
        fn = os.path.join(curr_dir, "lights", name)
        fsize = round(size / 100, 2)
        alpha = 1
        with open(fn, "w") as fp:
            print(
                f"""I
800
OBJ

TEXTURE {texture_file}
TEXTURE_LIT {texture_file}

POINT_COUNTS    0 0 0 0

""",
                file=fp,
            )
            ltext = LightType.TEXTURES[LightType.DEFAULT_TEXTURE_CODE]  # default
            if type(texture) in [list, tuple]:
                ltext = texture
            elif type(texture) is int:
                ltext = LightType.TEXTURES[texture]
            ls = f"LIGHT_CUSTOM 0 1 0 {round(color[0],2)} {round(color[1],2)} {round(color[2],2)} {alpha} {fsize} {ltext} UNUSED"
            logger.debug(f"create LIGHT_CUSTOM {name} ({size}, {intensity}): {ls}")
            for i in range(intensity):
                print(ls, file=fp)
        return name

    @staticmethod
    def create_taxiway_light(name: str, color: str, intensity: int, position: tuple = (0.0, 0.0, 0.0)) -> str:
        """Creates a light object file with content derived from parameters.

        Args:
            name (str): file name of light object
            color (tuple): RGB colors, each value between 0 and 1.
            intensity (int): number of times the lihgt unit is releated. The more the brighter and the less natural...

        returns:
            str: file name of ligght object
        """
        if name in LIGHT_TYPE_OBJFILES.values():
            logger.warning("cannot overwrite Follow the greens standard object files")
            return name
        curr_dir = os.path.dirname(os.path.realpath(__file__))
        fn = os.path.join(curr_dir, "lights", name)
        with open(fn, "w") as fp:
            print(
                f"""I
800
OBJ

POINT_COUNTS    0 0 0 0

""",
                file=fp,
            )
            if color not in "bgry" or len(color) != 1:
                color = "g"
            ls1 = f"LIGHT_NAMED taxi_{color} +0.05 0.01 0.07"
            ls2 = f"LIGHT_NAMED taxi_{color} -0.05 0.01 0.07"
            logger.debug(f"create LIGHT_NAMED {name} ({color}, {intensity})")
            for i in range(intensity):
                print(ls1, file=fp)
                print(ls2, file=fp)
        return name


class XPObject:

    def __init__(self, position, heading, index: int, dist: float = 0.0, sr_index: int = 0, sr_dist: float = 0.0):
        self.position = position
        self.heading = heading  # this should be the heading to the previous light

        self.edgeIndex = index  # # of edge of route, starting from 0
        self.distFromEdgeStart = dist  # dist from start of above edge

        self.srIndex = sr_index  # index on smooth route (last vertex, current edge), starting from 0
        self.distFromsrIndex = sr_dist  # dist from above vertex/start of edge

        self.params = []  # LIGHT_PARAM_DEF       full_custom_halo        9   R   G   B   A   S       X   Y   Z   F
        self.drefs = []
        self.lightObject = None
        self.xyz = None
        self.instance = None
        self.instanceOff = None

    def groundXYZ(self, latstr, lonstr, altstr):
        lat, lon, alt = (float(latstr), float(lonstr), float(altstr))
        x, y, z = xp.worldToLocal(lat, lon, alt)  # this return proper altitude
        probe = xp.createProbe(xp.ProbeY)
        info = xp.probeTerrainXYZ(probe, x, y, z)
        if info.result == xp.ProbeError:
            logger.debug("terrain error")
            x, y, z = xp.worldToLocal(lat, lon, alt)
        elif info.result == xp.ProbeMissed:
            logger.debug("terrain Missed")
            x, y, z = xp.worldToLocal(lat, lon, alt)
        elif info.result == xp.ProbeHitTerrain:
            # logger.debug("Terrain info is [{}] {}".format(info.result, info))
            x, y, z = (info.locationX, info.locationY, info.locationZ)
            # (lat, lng, alt) = xp.localToWorld(info.locationX, info.locationY, info.locationZ)
            # logger.debug('lat, lng, alt is {} feet'.format((lat, lng, alt * 3.28)))
        xp.destroyProbe(probe)
        # (x, y, z) = xp.worldToLocal(float(light.position.lat), float(light.position.lon), alt)
        return (x, y, z)

    def place(self, lightType, lightTypeOff=None):
        self.lightObject = None
        if not lightType.has_obj:
            logger.debug(f"lightType {lightType.name} appears to have no object")
            return
        self.lightObject = lightType.obj
        pitch, roll, alt = (0, 0, 0)
        x, y, z = self.groundXYZ(self.position.lat, self.position.lon, alt)
        self.xyz = (x, y, z, pitch, self.heading, roll)

        if lightTypeOff is not None and self.instanceOff is None:
            if lightTypeOff.has_obj:
                self.instanceOff = xp.createInstance(lightTypeOff.obj, self.drefs)
                xp.instanceSetPosition(self.instanceOff, self.xyz, self.params)
                # logger.debug("light off placed")
            else:
                logger.debug(f"lightType off {lightTypeOff.name} appears to have no object, not placed")

    def on(self):
        if self.xyz is None:
            logger.debug("light not placed")
            return
        if self.lightObject is not None and self.instance is None:
            self.instance = xp.createInstance(self.lightObject, self.drefs)
            xp.instanceSetPosition(self.instance, self.xyz, self.params)

    def off(self):
        if self.instance is not None:
            xp.destroyInstance(self.instance)
            self.instance = None

    def move(self, lat: float, lon: float, hdg: float, elev: float = 0.0, fwd: float = 0.0):
        if self.instance is None:
            return
        if fwd != 0.0:
            l_hdg = hdg if fwd > 0 else hdg + 180
            p = destination(Point(lat=lat, lon=lon), brngDeg=l_hdg, d=abs(fwd))
            lat = p.lat
            lon = p.lon
        pitch, roll, alt = (0, 0, 0)
        x, y, z = self.groundXYZ(lat, lon, alt)
        # if fwd != 0.0:
        #     x, y = self.coordinates_of_adjusted_ref(x, z, fwd, 0, hdg)
        xyz = (x, y + elev, z, pitch, hdg, roll)
        xp.instanceSetPosition(self.instance, xyz, self.params)

    def destroy(self):
        # should use __del__
        self.off()
        if self.instanceOff is not None:
            xp.destroyInstance(self.instanceOff)
            self.instanceOff = None

    def ahead(self, dist: float) -> Point:
        return destination(self.position, self.heading, dist)


class Light(XPObject):
    # A light to follow, or a stopbar light
    # Holds a referece to its instance
    def __init__(self, lightType, position, heading, index, dist: float = 0, sr_index: int = 0, sr_dist: float = 0.0):
        self.lightType = lightType
        XPObject.__init__(self, position, heading, index, dist, sr_index, sr_dist)


class Stopbar:
    # A set of red lights perpendicular to the taxiway direction (=heading).
    # Width is set by the taxiway width code if available, F (very wide) as default.
    # Holds a referece to its lights
    def __init__(
        self,
        position,
        heading,
        index,
        size: TAXIWAY_WIDTH_CODE = TAXIWAY_WIDTH_CODE.F,
        distance_between_stoplights: int = DISTANCE_BETWEEN_STOPLIGHTS,
        light: LIGHT_TYPE = LIGHT_TYPE.STOP,
        use_wigwag: bool = True,
    ):
        self.lights = []
        self.position = position
        self.heading = heading
        self.lightStringIndex = index
        self.width = TAXIWAY_WIDTH[size.value].value
        self.distance_between_stoplights = distance_between_stoplights
        self.use_wigwag = use_wigwag
        self.light = light  # LIGHT_TYPE.WARNING if ADD_WIGWAG else light
        self._on = False
        self._cleared = False
        self.make()

    @property
    def cleared(self) -> bool:
        return self._cleared

    def clear(self):
        logger.debug(f"STOPBAR at light {self.lightStringIndex} CLEARED")
        self._cleared = True

    def make(self):
        numlights = int(self.width / self.distance_between_stoplights)
        side = 1

        if numlights < 4:
            logger.warning(f"stopbar has not enough lights {numlights}, setting to 4 minimum")
            numlights = 4

        # centerline
        self.lights.append(Light(self.light, self.position, 0, 0))

        # one side of centerline
        brng = self.heading + 90
        for i in range(numlights):
            pos = destination(self.position, brng, i * self.distance_between_stoplights)
            self.lights.append(Light(self.light, pos, 0, i))
        skip = 0
        if self.use_wigwag:
            pos = destination(self.position, brng, (numlights + side) * self.distance_between_stoplights)
            self.lights.append(Light(LIGHT_TYPE.RUNWAY_GUARD, pos, self.heading, numlights))
            skip = 1

        # the other side of centerline
        brng = self.heading - 90
        for i in range(numlights):
            pos = destination(self.position, brng, i * self.distance_between_stoplights)
            self.lights.append(Light(self.light, pos, 0, numlights + i + skip))
        if self.use_wigwag:
            pos = destination(self.position, brng, (numlights + side) * self.distance_between_stoplights)
            self.lights.append(Light(LIGHT_TYPE.RUNWAY_GUARD, pos, self.heading, 2 * numlights + skip))

    def place(self, lightTypes, lightTypeOff=None):
        for light in self.lights:
            light.place(lightTypes[light.lightType], lightTypeOff)
        logger.debug(f"stop bar at {self.lightStringIndex} {len(self.lights)} lights placed")

    def on(self):
        for light in self.lights:
            light.on()
        self._on = True
        logger.debug(f"stop bar at {self.lightStringIndex} on")

    def off(self):
        for light in self.lights:
            light.off()
        self._on = False
        logger.debug(f"stop bar at {self.lightStringIndex} off")

    def destroy(self):
        for light in self.lights:
            light.destroy()
        logger.debug(f"stop bar at {self.lightStringIndex} destroyed")


NO_SEGMENT = -1


class LightString:
    # Note to self:
    # We can safely assume that since distance between lights is fairly small (10-30 meters)
    # when we are at light index 75, and there is a stop bat at light index 108,
    # we can safely assume that the distance remaining before the stop is
    #    (108-75)*distance_between_green_lights
    # No need for sophisticated calculation. Error is at most distance_between_green_lights.

    def __init__(self, airport, aircraft, ui, preferences: dict = {}, has_light: bool = True, use_taxiway_lights: bool = False, fr: float = 0.0):
        self.airport = airport  # get some lighting preference from there
        self.aircraft = aircraft  # get some rabbit preference from there
        self.prefs = preferences  # get FtG preference from there
        self.light_objects = LIGHT_TYPE_OBJFILES_TAXIWAY if use_taxiway_lights else LIGHT_TYPE_OBJFILES
        self.fr = fr

        self.lights = []  # all green lights from start to destination indexed from 0 to len(lights)
        self.stopbars = []  # Keys of this dict are green light indices.
        self.pulseLightInstance = None
        self.currentSegment = NO_SEGMENT
        self.rabbitIdx = 0
        self.rabbitCanRun = False
        self.rabbitRunning = False
        self.refrabbit = "FtG:rabbit"
        self.flrabbit = None
        self.rabbitRunning = False
        self.old_msg = ""

        # Rabbit mode
        self._rabbit_mode = RABBIT_MODE.MED
        self._may_adjust_rabbit = True
        self.last_updated = datetime.now() - timedelta(seconds=MAX_UPDATE_FREQUENCY)
        self.manual_mode = False

        self.route = None  # route as returned by graph.find(), i.e. a list of vertex indices.
        self._days = 0

        # g_ and r_ are for graphic objects (lights, green and red)
        self.drefs = []
        self.params = []
        self.txy_light_obj = None
        self.stp_light_obj = None
        self.xyzPlaced = False
        self.oldStart = -1
        self.lastLit = 0
        self.lightTypes = None
        self.taxiway_alt = 0
        self.use_wigwag = get_global("ADD_WIGWAG", preferences=self.prefs)
        self._hasLight = has_light
        logger.debug(f"has_light={has_light} -> {self.hasLight}")
        self._on_active = False
        self.airport_light_level = xp.findDataRef(AMBIANT_RWY_LIGHT_VALUE)  # [off, lo, med, hi] = [0, 0.25, 0.5, 0.75, 1]
        self.runway_level_original = 1.0
        self.newLastLit = 0
        self.old_msg2 = ""
        self.last_dist_from_acf_to_next_vtx = -1

        # PREFERENCES
        #
        # manages hierarchy aircraft -> airport -> global (-> default)
        #
        # S H O W   T A X I W A Y
        #
        # distance_between_taxiway_lights / DISTANCE_BETWEEN_LIGHTS
        # this is used by Show Taxiway procedure
        #
        # starts with global default value
        self.distance_between_taxiway_lights = get_global("DISTANCE_BETWEEN_LIGHTS", self.prefs)  # this never changes
        self.distance_between_taxiway_lights_from = "global"
        # has it been set at airport level?
        if airport.hasPreferences():
            if airport.distance_between_taxiway_lights_pref:
                self.distance_between_taxiway_lights = airport.distance_between_taxiway_lights
                self.distance_between_taxiway_lights_from = "airport"
        logger.debug(f"distance_between_taxiway_lights {self.distance_between_taxiway_lights}m (from {self.distance_between_taxiway_lights_from})")

        #
        # F O L L O W   T H E   G R E E N S
        #
        # distance_between_green_lights
        # this is used by Follow the greens procedure
        #
        # starts with global default value
        self.distance_between_green_lights = get_global("DISTANCE_BETWEEN_GREEN_LIGHTS", self.prefs)  # this never changes
        self.distance_between_green_lights_from = "global"
        # has it been set at airport level, may be forced by Cursor needs?
        if airport.distance_between_green_lights_pref:
            self.distance_between_green_lights = airport.distance_between_green_lights
            self.distance_between_green_lights_from = "airport"
        logger.debug(f"distance_between_green_lights {self.distance_between_green_lights}m (from {self.distance_between_green_lights_from})")

        # Options
        self.lead_off_lights = int(float(get_global("LEAD_OFF_RUNWAY_DISTANCE", preferences=self.prefs)) / self.distance_between_green_lights)
        self.rwy_twy_lights = self.lead_off_lights  # initial valu
        self.add_light_at_vertex = get_global("ADD_LIGHT_AT_VERTEX", preferences=self.prefs)
        self.add_light_at_last_vertex = get_global("ADD_LIGHT_AT_LAST_VERTEX", preferences=self.prefs)
        self.distance_between_stoplights = get_global("DISTANCE_BETWEEN_STOPLIGHTS", preferences=self.prefs)
        self.min_segments_before_hold = get_global("MIN_SEGMENTS_BEFORE_HOLD", preferences=self.prefs)

        # rabbit_length (in distance, meters)
        #
        # starts with global default value
        self.rabbit_length = get_global("RABBIT_LENGTH", self.prefs)  # this never changes
        self.rabbit_length_from = "global"
        # has it been set at airport level?
        if airport.hasPreferences():
            if airport.rabbit_length_pref:
                self.rabbit_length = airport.rabbit_length
                self.rabbit_length_from = "airport"
        # has it been set at aircraft level?
        if aircraft.hasPreferences():
            if aircraft.rabbit_length_pref:
                self.rabbit_length = aircraft.rabbit_length
                self.rabbit_length_from = "aircraft"
        # was it set at UI level?
        if ui.advanced_options:
            self.rabbit_length = ui.rabbit_length * self.distance_between_green_lights  # user supplies # of lights
            self.rabbit_length_from = "user"

        # >>> num_rabbit_lights is what is used by the flight loop
        self.num_rabbit_lights = int(self.rabbit_length / self.distance_between_green_lights)  # this adjusts with acf speed
        if self.num_rabbit_lights == 0 and self.rabbit_length > 0:
            logger.debug(f"rabbit_length set to at least {HARDCODED_MIN_RABBIT_LENGTH} lights")
            self.num_rabbit_lights = HARDCODED_MIN_RABBIT_LENGTH
        logger.debug(f"rabbit_length {self.rabbit_length}m (from {self.rabbit_length_from}), {self.num_rabbit_lights} lights")
        self.base_num_lights = self.num_rabbit_lights

        # rabbit_speed (in seconds)
        #
        # starts with global default value
        self.rabbit_speed = 0
        self.rabbit_speed_from = "no rabbit"
        self.rabbit_duration = 0
        if self.base_num_lights > 0:
            self.rabbit_speed = get_global("RABBIT_SPEED", self.prefs)  # this never changes
            self.rabbit_speed_from = "global"
            # has it been set at airport level?
            if airport.hasPreferences():
                if airport.rabbit_speed_pref:
                    self.rabbit_speed = airport.rabbit_speed
                    self.rabbit_speed_from = "airport"
            # has it been set at aircraft level?
            if aircraft.hasPreferences():
                if aircraft.rabbit_speed_pref:
                    self.rabbit_speed = aircraft.rabbit_speed
                    self.rabbit_speed_from = "aircraft"
            if ui.advanced_options and ui.rabbit_speed is not None:
                self.rabbit_speed = ui.rabbit_speed
                self.rabbit_speed_from = "user"
            logger.debug(f"rabbit_speed {self.rabbit_speed} (from {self.rabbit_speed_from})")

            # >>> rabbit_duration is what is used by the flight loop (= # of frames)
            default_duration = FTG_SPEED_PARAMS[RABBIT_MODE.MED][2]
            self.rabbit_duration = default_duration  # this adjusts with acf speed
            if self.fr > 0 and self.rabbit_speed > 0 and self.base_num_lights > 0:
                self.rabbit_duration = int(self.fr * self.rabbit_speed / self.base_num_lights)
                if self.rabbit_duration == 0:
                    self.rabbit_duration = default_duration
            logger.debug(f"rabbit_duration {self.rabbit_duration} (frame rate {round(self.fr, 2)} fps)")
        else:
            logger.debug("rabbit disabled (no light)")

        # lights_ahead
        #
        # starts with global default value
        self.lights_ahead = get_global("LIGHTS_AHEAD", self.prefs)  # this never changes
        self.lights_ahead_from = "global"
        # has it been set at airport level?
        if airport.hasPreferences():
            if airport.lights_ahead_pref:
                self.lights_ahead = airport.lights_ahead
                self.lights_ahead_from = "airport"
        # has it been set at aircraft level?
        if aircraft.hasPreferences():
            if aircraft.lights_ahead_pref:
                self.lights_ahead = int(aircraft.lights_ahead / self.distance_between_green_lights)
                logger.debug(f"lights_ahead physical units: {aircraft.lights_ahead}m")
                if self.lights_ahead == 0 and aircraft.lights_ahead > 0:
                    logger.debug("lights_ahead set to at least 10 lights")
                    self.lights_ahead = 10
                self.lights_ahead_from = "aircraft"
        if ui.advanced_options:
            self.lights_ahead = ui.lights_ahead
            self.lights_ahead_from = "ui"
        logger.debug(f"lights_ahead {self.lights_ahead} (from {self.lights_ahead_from})")
        self.num_lights_ahead = self.lights_ahead

        # initialisation
        self.new_num_rabbit_lights = self.num_rabbit_lights
        self.new_num_lights_ahead = self.num_lights_ahead
        self.new_rabbit_duration = self.rabbit_duration

        # control logged info
        self._info_sent = False
        if has_light:
            logger.info(
                f"rabbit: length={self.num_rabbit_lights}, speed={abs(self.rabbit_duration)}, ahead={abs(self.num_lights_ahead)}, greens={self.distance_between_green_lights}m"
            )
        else:
            logger.info(
                f"rabbit: length={self.num_rabbit_lights}, speed={abs(self.rabbit_duration)}, ahead={abs(self.num_lights_ahead)}, greens={self.distance_between_green_lights}m"
            )
            logger.info(f"no lights, res={self.distance_between_green_lights}m")

    @property
    def segments(self):
        return len(self.stopbars)

    def destroy(self):
        # Destroy each green light
        self.rabbitCanRun = False
        if self.lights is not None and type(self.lights) is list and len(self.lights) > 0:
            for light in self.lights:
                light.destroy()
            logger.debug("destroyed greens")

        # Destroy each stopbar
        if self.stopbars is not None and type(self.stopbars) is list and len(self.stopbars) > 0:
            for sb in self.stopbars:
                sb.destroy()
            logger.debug("destroyed stop bars")

        # Unload light objects
        LightType.unload()
        logger.debug("unloaded light objects")

    # INFO
    #
    def features(self):
        """Return GeoJSON features for debugging.

        NOTE: This only affects exported marker colours (e.g. ftg_ls.geojson).
        In-sim light colours are controlled by the OBJ lights created/loaded in loadObjects().
        """
        # Colour-blind friendly markers (route cyan, stopbars magenta)
        route_hex = "#00d9ff"  # before "#00ff00"
        stop_hex = "#ff00ff"  # before "#ff0000"

        fc = []
        # Lights
        i = 0
        for light in self.lights:
            light.position.setProp(GEOJSON.MARKER_COLOR.value, route_hex)
            light.position.setProp(GEOJSON.MARKER_SIZE.value, "small")
            light.position.setProp("lightIndex", i)
            light.position.setProp("edgeIndex", light.edgeIndex)
            light.position.setProp("distFromEdgeStart", round(light.distFromEdgeStart, 2))
            light.position.setProp("srIndex", light.srIndex)
            light.position.setProp("distFromsrIndex", round(light.distFromsrIndex, 2))
            i = i + 1
            fc.append(light.position.feature())
        # logger.debug(f"added {len(self.lights)} lights")
        # Stop lights
        for sb in self.stopbars:
            for light in sb.lights:
                light.position.setProp(GEOJSON.MARKER_COLOR.value, stop_hex)
                light.position.setProp(GEOJSON.MARKER_SIZE.value, "small")
                light.position.setProp("lightStringIndex", sb.lightStringIndex)
                light.position.setProp("lightBarIndex", light.edgeIndex)
                fc.append(light.position.feature())
        # logger.debug(f"added {len(self.stopbars)} stopbars")
        # logger.debug(f"{len(fc)} features")
        return fc

    def printSegments(self):
        # for debugging purpose
        logger.info(f"added {len(self.lights)} lights, {self.segments + 1} segments, {len(self.stopbars)} stop bars")
        if len(self.stopbars) > 0:
            segs = []
            sbars = []
            last = 0
            for i in range(len(self.stopbars)):
                sbars.append(str(self.stopbars[i].lightStringIndex))
                segs.append(f"#{i}:{last}-{self.stopbars[i].lightStringIndex - 1}")
                last = self.stopbars[i].lightStringIndex
            segs.append(f"#{len(self.stopbars)}:{last}-{self.lastLightIndex}")
            logger.debug("segments: " + ", ".join(segs))
            logger.debug("stop bars at indices: " + ", ".join(sbars))
        else:
            logger.debug(f"one segment 0-{len(self.lights)-1}")
            logger.debug("no stop bar")

        logger.debug(f"distance between taxiway center lights: {self.distance_between_green_lights} m")
        logger.debug(f"lights ahead: {self.num_lights_ahead},  {self.aircraft.lights_ahead} m")
        logger.debug(f"rabbit: length: {self.num_rabbit_lights} lights, {self.aircraft.rabbit_length} m")
        logger.debug(f"runway lead-off lights: {self.lead_off_lights} lights, {float(get_global('LEAD_OFF_RUNWAY_DISTANCE', preferences=self.prefs))} m")
        if logger.level <= 10:
            fn = os.path.join(os.path.dirname(__file__), "..", "ftg_ls.geojson")
            fc = FeatureCollection(features=self.features())
            fc.save(filename=fn)
            logger.debug(f"greens saved in {os.path.abspath(fn)}")

    def initial(self, coord, heading):
        # where is the first light compare to coord?
        start = Point(coord[0], coord[1])
        brng = bearing(start, self.lights[0].position)
        dist = distance(start, self.lights[0].position)
        return [
            10 * round(brng / 10),
            10 * round(dist / 10),
            abs(brng - convertAngleTo360(heading)),
        ]

    def clearCurrentStopbar(self):
        if self.currentSegment < len(self.stopbars):
            self.stopbars[self.currentSegment].clear()
            logger.debug(f"stopbar {self.currentSegment} cleared")

    def nextStopbar(self) -> Stopbar | None:
        i = self.currentSegment if self.validCurrentSegment() else 0
        while i < len(self.stopbars):
            if not self.stopbars[i].cleared:
                return self.stopbars[i]
            # logger.debug(f"stopbar {i} already cleared")
            i = i + 1
        # no more stop bar? return last light, even it is not a stop
        # i0 = self.currentSegment if self.validCurrentSegment() else 0
        # logger.debug(f"stopbars after {i0} all cleared (curr={self.currentSegment})")
        return None

    def nextStop(self) -> int:
        # index of light where should stop next
        # skipping stopbar that are cleared
        sb = self.nextStopbar()
        if sb is None:
            logger.debug("returning last light")
            return self.lastLightIndex
        return sb.lightStringIndex

    def mustStopAt(self, nextStop: int) -> bool:
        # Return true if nextStop is last light and there is no stop bar at the last light
        logger.debug(f"must stop at {nextStop}?")
        if len(self.stopbars) > 0:
            last_light = self.lastLightIndex
            if nextStop == last_light:
                logger.debug(f"next stop is last light ({nextStop})")
                lastStopBar = self.stopbars[-1]
                r = lastStopBar.lightStringIndex == last_light
                t = "" if r else "not "
                if r:
                    logger.debug(f"last stop bar is {t}at last light ({lastStopBar.lightStringIndex} = {last_light}), returning {r}")
                return r
            r = self.stopCleared(nextStop)
            logger.debug(f"next stop is not last light ({nextStop} != {last_light}), next stop bar cleared={r}, returning {not r}")
            return not r
        logger.debug(f"no stopbar ({nextStop}), returning False")
        return False

    def stopCleared(self, nextStop: int) -> bool:
        # Is stopbar after nextStop cleared?
        # 1. Find stopbar
        s = None
        i = 0
        while s is None and i < len(self.stopbars):
            if self.stopbars[i].lightStringIndex < nextStop:  # if nextStop provided by nextStop(), lightStringIndex == nextStop
                i += 1
                continue
            s = self.stopbars[i]
        if s is None:
            logger.debug(f"at {nextStop}, no stop bar found at or after, cleared=True")
            return True
        # 2. Is it cleared
        logger.debug(f"at {nextStop}, next stop bar at {s.lightStringIndex}, cleared={s.cleared}")
        return s.cleared

    def toNextStop(self, position):
        # light index of next stop position and distance to it
        ns = self.nextStop()
        light = self.lights[ns]
        point = Point(position[0], position[1])
        d = distance(point, light.position)
        c, d2 = self.closest(position)
        d3 = abs(c - ns) * self.distance_between_green_lights
        # logger.debug(f"control: closest={c} (at {round(d2, 1)}m), next stop={ns}, d calc={round(d3, 1)}m, d mesure={round(d, 1)}m")
        return [ns, d]

    def closest(self, position, after: int = 0):
        # Find closest light to position (often aircraft)
        dist = math.inf
        idx = None
        point = Point(position[0], position[1])
        for i in range(after, len(self.lights)):
            light = self.lights[i]
            d = distance(point, light.position)
            if d < dist:
                dist = d
                idx = i

        return [idx, dist]

    def lightAhead(self, index_from: int, ahead: float) -> tuple:
        move = int(ahead / self.distance_between_green_lights)
        left = ahead - move * self.distance_between_green_lights
        idx = min(index_from + move, self.lastLightIndex)
        return self.lights[idx], idx, left

    # INIT
    #
    def loadObjects(self):
        lightsConfig = self.prefs.get("Lights", {})
        DEFAULT_LIGHT_VALUES = {
            "name": f"ftglight{randint(1000,9999)}.obj",
            "color": [1, 1, 1],  # white
            "size": 20,
            "intensity": 20,
            "texture": LightType.DEFAULT_TEXTURE_CODE,
        }
        self.lightTypes = {}
        for k, f in self.light_objects.items():
            if self._days == 44 and k != LIGHT_TYPE.STOP:
                eggfn = LightType.create(name="egg.obj", color=(0.9, 0.1, 0.9), size=18, intensity=10, texture=LightType.DEFAULT_TEXTURE_CODE)
                self.lightTypes[k] = LightType(k, eggfn)
            elif type(f) is str:
                self.lightTypes[k] = LightType(k, f)
            elif type(f) in [tuple, list]:
                fn = LightType.create(name=f[0], color=f[1], size=f[2], intensity=f[3], texture=f[4])
                self.lightTypes[k] = LightType(k, fn)
            if k in lightsConfig:
                cfg = lightsConfig.get(k)
                if type(cfg) is dict:
                    if "taxiway" in cfg:
                        l = cfg.get("taxiway", "g:2")
                        a = l.split(":")
                        if len(a) == 2:
                            name = f"ftglight{randint(1000,9999)}.obj"
                            fn = LightType.create_taxiway_light(name=name, color=a[0], intensity=int(a[1]))
                            self.lightTypes[k] = LightType(k, fn)
                            logger.debug(f"created preferred taxiway light {a} ({name})")
                            continue
                        else:
                            logger.debug(f"invalid preferred taxiway light {l}")
                    thisLightConfig = DEFAULT_LIGHT_VALUES | cfg
                    if not thisLightConfig["name"].endswith(".obj"):
                        thisLightConfig["name"] = thisLightConfig["name"] + ".obj"
                    fn = LightType.create(**thisLightConfig)
                    self.lightTypes[k] = LightType(k, fn)
                    logger.debug(f"created preferred light {thisLightConfig}")
                elif type(cfg) is str:  # simple alternate name for obj file
                    self.lightTypes[k] = LightType(k, cfg)
                    logger.debug(f"created preferred light named {cfg}")
                else:
                    logger.warning(f"invalid config {lightsConfig.get(k)} for light{k}, ignored")
                    continue
        logger.debug("light objects loaded")
        return True

    def mkStopbar(self, lightIndex, src, dst, extremity="end", size: TAXIWAY_WIDTH_CODE = TAXIWAY_WIDTH_CODE.E, light: LIGHT_TYPE = LIGHT_TYPE.STOP):
        # We make a stopbar after the green light index lightIndex
        if size is None:
            size = TAXIWAY_WIDTH_CODE.E
        brng = bearing(src, dst)
        start = None
        if extremity == "end":
            start = dst
        else:
            start = src
        stopbar = Stopbar(position=start, heading=brng, index=lightIndex, size=size, light=light, use_wigwag=self.use_wigwag)
        self.stopbars.append(stopbar)
        logger.debug(f"added stopbar at light index {lightIndex}")

        return stopbar.lights

    def nextTaxiwayLight(self, position, edge) -> LIGHT_TYPE:
        # This is to provide alternate green/amber light
        # on runway Lead-Off lights to taxiway.
        # Lights are green/amber on runway, then a few more until on taxiway.
        # Then all green as normal taxiway.
        # This is ONLY if the aircraft is on the runway, and just for the lights
        # to lead it off runway. (This is not for "all" lead-off lights and all runways.)
        #
        # logger.debug(f"nextTaxiwayLightEdge: {edge.start.id}-{edge.end.id}, active={edge.has_active()}, {edge.mkActives()}, {edge.has_active()}, {len(edge.active)}")
        if self.route.arrival_runway is not None:  # on runway may need lead-off ligths
            self.taxiway_alt = self.taxiway_alt + 1  # alternate
            if self.rwy_twy_lights == self.lead_off_lights:  # always on runway
                if pointInPolygon(position, self.route.arrival_runway.polygon):
                    logger.debug(f"on runway, alternate {LIGHT_TYPE.RUNWAY if self.taxiway_alt % 2 == 0 else LIGHT_TYPE.RUNWAY_ALT}")
                    return LIGHT_TYPE.RUNWAY if self.taxiway_alt % 2 == 0 else LIGHT_TYPE.RUNWAY_ALT
            # no longer on runway, keep alterning for a few lights
            self.rwy_twy_lights = self.rwy_twy_lights - 1
            if self.rwy_twy_lights > 0:
                logger.debug(f"not on runway, leaving, alternate {LIGHT_TYPE.RUNWAY if self.taxiway_alt % 2 == 0 else LIGHT_TYPE.RUNWAY_ALT}")
                return LIGHT_TYPE.RUNWAY if self.taxiway_alt % 2 == 0 else LIGHT_TYPE.RUNWAY_ALT
            if not self._info_sent:
                logger.debug("no longer on runway, using taxiway lights")
                self._info_sent = True

        if not self._info_sent:
            logger.debug("not on runway, using taxiway lights")
            self._info_sent = True

        # if edge.direction == TAXIWAY_DIRECTION.ONEWAY:
        #     return LIGHT_TYPE.ONEWAY
        # if edge.is_inner_only:
        #     return LIGHT_TYPE.INNER
        # if edge.is_outer_only:
        #     return LIGHT_TYPE.OUTER
        # if edge.has_active(TAXIWAY_ACTIVE.ARRIVAL):
        #     return LIGHT_TYPE.ACTIVE_ARR
        # if edge.has_active(TAXIWAY_ACTIVE.DEPARTURE):
        #     return LIGHT_TYPE.ACTIVE_DEP
        # if edge.has_active(TAXIWAY_ACTIVE.ILS):
        #     return LIGHT_TYPE.ACTIVE_ILS
        if edge.has_active():
            if not self._on_active:
                logger.debug(f"edge is active ({edge.mkActives()})")
                self._on_active = True
            return LIGHT_TYPE.ACTIVE

        self._on_active = False
        directional = (
            LIGHT_TYPE.TAXIWAY
            if edge.direction in [TAXIWAY_DIRECTION.TWOWAY, TAXIWAY_DIRECTION.BOTH] or edge.usage2 in [TAXIWAY_DIRECTION.TWOWAY, TAXIWAY_DIRECTION.BOTH]
            else LIGHT_TYPE.TAXIWAY_ALT
        )
        return directional

    def placeLights(self):
        loff = self.lightTypes[LIGHT_TYPE.OFF] if self.hasLight else None
        logger.debug(f"light off {loff}")
        t = 0
        for light in self.lights:
            light.place(self.lightTypes[light.lightType], loff)
            t += 1
        logger.debug(f"{t} regular lights placed")

        for sb in self.stopbars:
            sb.place(self.lightTypes, loff)
            t += len(sb.lights)

        self.xyzPlaced = True
        logger.debug(f"total: {t} lights placed")
        return True

    def populate(self, ftg, onRunway: bool = False):
        # @todo: If already populated, must delete lights first
        logger.debug(f"populate: on runway = {onRunway}")

        route = ftg.route
        move = ftg.move
        # Transfer UI values to airport for use
        if not ftg.ui.use_car and ftg.ui.advanced_options:
            self.lights_ahead = ftg.ui.lights_ahead
            self.lights_ahead_pref = True
            self.rabbit_length = ftg.ui.rabbit_length
            self.rabbit_length_pref = True
            self.rabbit_speed = ftg.ui.rabbit_speed
            self.rabbit_speed_pref = True
            logger.info(f"using ui values for greens (la={self.lights_ahead}, rl={self.rabbit_length}, rs={self.rabbit_speed})")

        self.route = route
        graph = route.graph
        thisLights = []
        onILSvtx = False
        onILSidx = None
        onRwy = onRunway

        if len(self.lights) > 0:
            self.destroy()

        currVertex = graph.get_vertex(route.route[0])
        currPoint = currVertex

        # PART 1: Place stop bars, etc.
        #
        # BEGIN OF ROUTE
        for i in range(1, len(route.route)):
            nextVertex = graph.get_vertex(route.route[i])
            logger.debug(f"at vertex {i}, {nextVertex.id}, {len(thisLights)}")

            thisEdge = graph.get_edge(currVertex.id, nextVertex.id)
            distToNextVertex = thisEdge.cost
            brng = bearing(currVertex, nextVertex)  # make sure we have it the right orientation

            # logger.debug(f"thisEdge: {currVertex.id}-{thisEdge.end.id}, {thisEdge.usage}, {thisEdge.mkActives()}, rwy={onRwy}, ils={False if not onILSvtx else True}")
            if not onILSvtx and thisEdge.has_active(TAXIWAY_ACTIVE.ILS):  # remember entry into ILS zone
                logger.debug(f"thisEdge start active ils section: {thisEdge.start.id}-{thisEdge.end.id}, route vertex={i}, usage={thisEdge.usage}")
                onILSvtx = currVertex
                onILSidx = len(thisLights)
            elif onILSvtx and not thisEdge.has_active(TAXIWAY_ACTIVE.ILS) and not thisEdge.has_active(TAXIWAY_ACTIVE.DEPARTURE):  # no longer an ILS zone
                logger.debug(f"thisEdge ends active ils section, and not followed by active departure: route vertex={i}, {thisEdge.usage}")
                onILSvtx = False

            # logger.debug("dist to next: bearing: %f, distance: %f, type: %s", brng, distToNextVertex, thisEdge.usage)  # noqa: E501

            if move == MOVEMENT.DEPARTURE and thisEdge.has_active(TAXIWAY_ACTIVE.DEPARTURE):
                # must place a stopbar
                stopbarAt = currVertex
                lightAtStopbar = len(thisLights)
                if onILSvtx:
                    stopbarAt = onILSvtx
                    lightAtStopbar = onILSidx  # we also remember the light# where we should place the stopbar.
                    onILSvtx = False
                    logger.debug(f"potential stop bar on departure before previous ils at vertex={stopbarAt.id}, {lightAtStopbar}")
                else:
                    logger.debug(f"potential stop bar on departure at vertex={stopbarAt.id}, {lightAtStopbar} (no ils before)")

                # We remember the light index in the stopbar name. That way we can light the green up to the stopbar and light the stopbar
                # Yup, orientation may be funny, may be not square to [currVertex,nextVertex].  @todo
                if not onRwy:  # If we are on a runway, we assume that no stopbar is necessary to leave the runway
                    logger.debug(f"departure: not on runway at route vertex={i}, {thisEdge.usage}, adding stop bar at vertex {stopbarAt.id}")
                    self.mkStopbar(
                        lightIndex=lightAtStopbar,
                        src=stopbarAt,
                        dst=nextVertex,
                        extremity="start",
                        size=thisEdge.width_code,
                    )
                    onRwy = True  # We assume that we a setting a stopbar before a runway crossing. (26/1/2026: Ouch is that correct?)
                else:
                    logger.debug(f"departure: on runway #={i}, usage={thisEdge.usage}, active={thisEdge.mkActives()}")
                    if thisEdge.usage != "runway" and not thisEdge.has_active(TAXIWAY_ACTIVE.DEPARTURE):
                        # if consecutive active departure segments, do not stop for them
                        logger.debug(f"departure: no longer on runway at edge {i}")
                        onRwy = False

            # note: if move=arrival, we should not stop on the first taxiway segment, but we may have to cross another runway further on...
            # the criteria here should be refined. test for active=arrival, and runway=runway where we landed. @todo.
            # @todo: check also for hasActive(ARRIVAL)? Or either or both?
            if move == MOVEMENT.ARRIVAL and thisEdge.has_active(TAXIWAY_ACTIVE.DEPARTURE) and i > self.min_segments_before_hold:  # must place a stop bar
                stopbarAt = currVertex  # but should avoid placing one as plane exits runway...
                lightAtStopbar = len(thisLights)
                if onILSvtx:
                    stopbarAt = onILSvtx
                    lightAtStopbar = len(thisLights)
                    logger.debug(f"potential stop bar on arrival before ils {i}, {lightAtStopbar}")
                    onILSvtx = False
                else:
                    logger.debug(f"potential stop bar on arrival {i}, {lightAtStopbar}")

                # We remember the light index in the stopbar name. That way we can light the green up to the stopbar and light the stopbar
                if not onRwy:  # If we are on a runway, we assume that no stopbar is necessary to leave the runway
                    logger.debug(f"arrival: on runway {i}, {thisEdge.usage}, adding stop bar at vertex {stopbarAt.id}")
                    self.mkStopbar(
                        lightIndex=lightAtStopbar,
                        src=stopbarAt,
                        dst=nextVertex,
                        extremity="start",
                        size=thisEdge.width_code,
                    )
                    onRwy = True  # We assume that we a setting a stopbar before a runway crossing.
                else:
                    logger.debug(f"arrival: not on runway {i}, {thisEdge.usage}")
                    if thisEdge.usage != "runway" and not thisEdge.has_active(TAXIWAY_ACTIVE.DEPARTURE):
                        # if consecutive active departure segments, do not stop for them
                        logger.debug(f"arrival: no longer on runway at edge {i}")
                        onRwy = False

            if onRwy and thisEdge.usage != "runway" and not thisEdge.has_active(TAXIWAY_ACTIVE.DEPARTURE):
                # if consecutive active departure segments, do not stop for them
                logger.debug(f"no longer on runway at edge {i}")
                onRwy = False

            currPoint = nextVertex
            currVertex = nextVertex
        # END OF ROUTE

        # PART 2: Lay green lights on smooth route
        #
        # BEGIN OF ROUTE
        tl = route.smoothRoute[-1].getProp(SMOOTH_ROUTE.TOTAL)
        el = int(tl / self.distance_between_green_lights) + 1
        logger.debug(f"placing about {el} green lights (sr={len(route.smoothRoute)} segments, total length={round(tl, 1)}m)..")
        srCurrPoint = (0, 0)
        currPoint = route.srDestination(i=srCurrPoint[0], dist=srCurrPoint[1])
        thisLights.append(Light(LIGHT_TYPE.FIRST, currPoint, 0, 0))
        logger.debug(f"at vertex 0, lights placed={len(thisLights)}")
        secure = len(route.smoothRoute) * 2
        i = 0
        while srCurrPoint[0] < (len(route.smoothRoute) - 1) and i < secure:
            r_idx = route.smoothRoute[srCurrPoint[0]].getProp(SMOOTH_ROUTE.ROUTE_INDEX)
            thisEdge = route.edges[r_idx]
            nextLightPos, d_brng, d_idx, d_dist = route.srAhead(i=srCurrPoint[0], dist=self.distance_between_green_lights, start=srCurrPoint[1])
            distFromVertex = distance(nextLightPos, route.vertices[r_idx])
            thisLights.append(Light(self.nextTaxiwayLight(nextLightPos, thisEdge), nextLightPos, d_brng, r_idx, distFromVertex, d_idx, d_dist))
            if len(thisLights) == 2:  # set heading of first light since we did not know it
                thisLights[0].heading = bearing(thisLights[0].position, thisLights[1].position)
            srCurrPoint = (d_idx, d_dist)
            # logger.debug(f"srCurrPoint={srCurrPoint} (i={i})")
            i += 1
        # END OF ROUTE
        logger.debug(f"..placed {len(thisLights)} green lights")

        # LAST VERTEX
        if self.add_light_at_last_vertex:  # may be we insert a last light at the last vertex?
            lastPoint = route.smoothRoute[-1]
            brgn = lastPoint.getProp(SMOOTH_ROUTE.BEARING)
            lastVertex = graph.get_vertex(route.route[-1])
            thisLights.append(Light(LIGHT_TYPE.LAST, lastVertex, brgn, len(route.route) - 2))
            logger.debug(f"added light at last vertex {route.route[-1].id} on edge# {len(route.route) - 2}, lights placed={len(thisLights)}")

        self.lights = thisLights

        last = 0
        for i in range(len(self.stopbars)):
            sb = self.stopbars[i]
            l_idx, l_dist = self.closest(position=(sb.position.lat, sb.position.lon))
            sb.lightStringIndex = l_idx
            logger.debug(f"stopbar {i}: {last}-{sb.lightStringIndex} (d={round(l_dist, 1)}m)")
            last = sb.lightStringIndex

        return thisLights

    # USAGE
    #
    def validCurrentSegment(self) -> bool:
        return self.currentSegment != NO_SEGMENT and self.currentSegment < len(self.stopbars)

    def atLastSegment(self) -> bool:
        return self.currentSegment == self.segments

    def nextSegment(self) -> Status:
        if self.validCurrentSegment():
            self.stopbars[self.currentSegment].clear()
            self.stopbars[self.currentSegment].off()
            logger.info(f"blackened segment #{self.currentSegment}/{self.segments}, cleared stop bar")
        if self.currentSegment == NO_SEGMENT:
            self.currentSegment = 0
            logger.info(f"first segment #{self.currentSegment}/{self.segments}")
        else:
            self.currentSegment += 1
        if self.currentSegment > self.segments:
            logger.info(f"no more segments #{self.currentSegment}/{self.segments}")
            return NoError("no more segments")
        ret = self.illuminateSegment()
        if not ret.status:
            return ret
        logger.info(f"illuminated segment #{self.currentSegment}/{self.segments}")
        return NoError("segment illuminated")

    def illuminateSegment(self):
        # Lights up a segment of lights between 2 stop bars
        if not self.lightTypes:
            if not self.loadObjects():
                return Error("Could not load light objects.")

        if not self.xyzPlaced:  # do it once and for all. Lights rarely move.
            if not self.placeLights():
                return Error("Could not place light objects.")

        start = 0
        end = 0
        if self.currentSegment >= len(self.stopbars):  # there might be more green lights after the last stopbars
            self.currentSegment = len(self.stopbars)  # can't be larger
            if self.currentSegment > 0:
                lastSb = self.stopbars[self.currentSegment - 1]
                start = lastSb.lightStringIndex
            end = len(self.lights)
            logger.debug(f"planning to illuminate last segment {self.currentSegment} between {start} and {end}")
        else:
            sbend = self.stopbars[self.currentSegment]
            if self.currentSegment > 0:
                sbbeging = self.stopbars[self.currentSegment - 1]
                start = sbbeging.lightStringIndex
            end = sbend.lightStringIndex
            logger.debug(f"planning to illuminate segment {self.currentSegment} between {start} and {end}")

        if start == end:
            logger.warning(f"planning to illuminate segment {self.currentSegment} between {start} and {end}: no light to illuminate")

        if (self.num_lights_ahead is None or self.num_lights_ahead == 0) and self.hasLight:
            # Instanciate for each green light in segment and stop bar
            logger.debug("no light ahead: illuminated whole greens")
            for i in range(start, end):
                self.lights[i].on()
            logger.debug(f"illuminated segment {self.currentSegment} between {start} and {end}")
            # map(lambda x: x.on(self.txy_light_obj), self.lights[start:end])
        else:
            logger.debug(f"lights will be turned on progressively in front of rabbit (la={self.num_lights_ahead}, hasLight={self.hasLight})")

        # Instanciate for each stop light
        # for sb in self.stopbars:
        if len(self.stopbars) > 0 and self.currentSegment < len(self.stopbars):
            sbend = self.stopbars[self.currentSegment]
            for light in sbend.lights:
                light.on()
            logger.debug(f"illuminated {len(sbend.lights)} stop lights")
            # map(lambda x: x.on(self.stp_light_obj), sbend.lights)
        else:
            logger.debug("no stop bar to illuminate")

        if not self.rabbitCanRun:
            self.rabbitCanRun = True

        return NoError("greens are set")

    def offToIndex(self, idx):
        if idx < len(self.lights):
            for i in range(self.lastLit, idx):
                self.lights[i].off()
            self.lastLit = idx
            logger.debug(f"turned off lights {idx} -> {self.lastLit}")
        # else: idx out of range?

    def onToIndex(self, idx):
        last = min(idx, len(self.lights))
        for i in range(self.lastLit, last):
            self.lights[i].on()
        # warning, verbose, since called at each rabbit flightloop
        logger.debug("turned on lights %d -> %d.", self.lastLit, last)

    # RABBIT
    #
    @property
    def hasLight(self) -> bool:
        if self._hasLight is not None:
            # logger.debug(f"haslLight1 {self._hasLight}")
            return self._hasLight
        return True

    @property
    def lastLightIndex(self) -> int:
        return -1 if self.lights is None or len(self.lights) == 0 else len(self.lights) - 1

    def isLastLight(self, index) -> bool:
        return index >= 0 and index == self.lastLightIndex

    def hasRabbit(self) -> bool:
        return self.hasLight and ((abs(self.rabbit_duration) > 0 and self.num_rabbit_lights > 0) or self.lights_ahead > 0)

    def resetRabbit(self):
        # set all lights
        maxl = min(len(self.lights), self.lastLit + self.num_rabbit_lights + self.num_lights_ahead)
        for i in range(self.lastLit, maxl):
            self.lights[i].on()
        logger.debug(f"reset: {self.lastLit} -> {maxl}")

    def newRabbitParameters(self, mode: RABBIT_MODE) -> tuple:
        # Adjust rabbit duration and length depending on mode
        adjustment = FTG_SPEED_PARAMS[mode]

        # length (m -> #lights)
        new_length = self.rabbit_length * adjustment[0]
        new_numlts = int(new_length / self.distance_between_green_lights)
        if new_numlts == 0 and new_length > 0:
            logger.debug(f"rabbit_length set to at least {HARDCODED_MIN_RABBIT_LENGTH} lights")
            new_numlts = HARDCODED_MIN_RABBIT_LENGTH
        logger.debug(f"new rabbit length {new_length}m, {new_numlts} lights")

        # speed
        default_duration = FTG_SPEED_PARAMS[RABBIT_MODE.MED][2]
        new_speed = self.rabbit_speed * adjustment[1]
        new_duration = default_duration
        if self.fr > 0 and new_speed > 0:
            new_duration = int(self.fr * new_speed / self.base_num_lights)
            if new_duration == 0:
                new_duration = default_duration
                logger.debug(f"new_duration forced to default {new_duration}")
            else:
                logger.debug(f"new rabbit duration {new_duration}")

        logger.debug(f"EXPERIMENTAL: new rabbit new_duration computed={new_duration} forced to static={adjustment[2]}, duration={round(adjustment[2] / self.fr, 2)}s")
        new_duration = adjustment[2]
        return new_numlts, new_duration, self.lights_ahead

    def changeRabbit(self, length: int, duration: float, ahead: int):
        if not self.hasRabbit():
            return
        self.new_num_rabbit_lights = max(HARDCODED_MIN_RABBIT_LENGTH, length) if length > 0 else 0
        self.new_num_lights_ahead = ahead
        self.new_rabbit_duration = duration

    def setNewLastLit(self, newLastLit: int):
        self.newLastLit = newLastLit

    def pulse(self, light):
        if LIGHT_TYPE.PULSE not in self.lightTypes:
            logger.warning("no object")
            return
        if light.xyz is None:
            logger.warning("no position")
            return
        if self.pulseLightInstance is None:
            self.pulseLightInstance = xp.createInstance(self.lightTypes[LIGHT_TYPE.PULSE].obj, [])
        xp.instanceSetPosition(self.pulseLightInstance, light.xyz, [])

    def pulseOff(self):
        if self.pulseLightInstance is not None:
            xp.destroyInstance(self.pulseLightInstance)
            self.pulseLightInstance = None

    def rabbitFLCB(self, elapsedSinceLastCall, elapsedTimeSinceLastFlightLoop, counter, inRefcon):
        # pylint: disable=unused-argument
        # show rabbit in front of plane.
        # plane is supposed to Follow the greens and it close to green light index self.lastLit.
        # We cannot use XP's counter because it does not increment by 1 just for us.
        try:
            return self.rabbit()
        except:
            logger.error("issue in rabbit flight loop, retrying in 5 seconds", exc_info=True)
        return 5.0

    def startFlightLoop(self):
        self.lastLit = 0
        self.acf_light_progress = 0
        self.last_acf_light_progress = 0
        self.last_acf_light_progress_cnt = 0

        if self.hasRabbit():
            if not self.rabbitRunning:
                self.flrabbit = xp.createFlightLoop(callback=self.rabbitFLCB, phase=xp.FlightLoop_Phase_BeforeFlightModel, refCon=self.refrabbit)
                xp.scheduleFlightLoop(self.flrabbit, 1.0, 1)  # starts in a second, arbitrary
                self.rabbitRunning = True
                logger.debug(f"rabbit started ({self.rabbitMode})")
            else:
                logger.debug(f"rabbit running ({self.rabbitMode})")
        else:
            logger.debug("no rabbit requested")

        # Dim runway lights according to preferences
        ll = get_global("RUNWAY_LIGHT_LEVEL_WHILE_FTG", preferences=self.prefs)
        ll = ll.lower()
        if ll.startswith("l"):
            ll = "lo"
        elif ll.startswith("m"):
            ll = "med"
        elif ll.startswith("h"):
            ll = "hi"
        elif ll.startswith("o"):
            ll = "off"
        if self.hasLight:
            self.runway_level_original = xp.getDataf(self.airport_light_level)
            if ll is not None:
                cmdref = xp.findCommand(AMBIANT_RWY_LIGHT_CMDROOT + ll)
                if cmdref is not None:
                    xp.commandOnce(cmdref)
                    currlevel = xp.getDataf(self.airport_light_level)
                    logger.debug(f"runway lights preference set to {ll} (original={self.runway_level_original}, during FtG={currlevel})")

    def stopFlightLoop(self):
        if self.rabbitRunning and self.flrabbit is not None:
            xp.destroyFlightLoop(self.flrabbit)
            self.pulseOff()
            self.rabbitRunning = False
            self.flrabbit = None
            logger.debug("rabbit stopped")
        else:
            logger.debug("rabbit not running")

        # Restore runway lights according to what it was
        if self.hasLight:
            level = AMBIANT_RWY_LIGHT.HIGH
            currlevel = self.runway_level_original
            if self.airport_light_level is not None:
                currlevel = xp.getDataf(self.airport_light_level)
            if currlevel != self.runway_level_original:
                if self.runway_level_original == 0:
                    level = AMBIANT_RWY_LIGHT.OFF
                elif self.runway_level_original <= 0.25:
                    level = AMBIANT_RWY_LIGHT.LOW
                elif self.runway_level_original <= 0.5:
                    level = AMBIANT_RWY_LIGHT.MEDIUM
                logger.debug(f"new level {level} ({currlevel} => {self.runway_level_original})")
                cmdref = xp.findCommand(AMBIANT_RWY_LIGHT_CMDROOT + level)
                if cmdref is not None:
                    xp.commandOnce(cmdref)
                    checklevel = xp.getDataf(self.airport_light_level)
                    logger.debug(f"runway lights restored to {level} (during FtG={currlevel}, after FtG={checklevel})")
                else:
                    logger.debug(f"runway lights command not found {AMBIANT_RWY_LIGHT_CMDROOT + level}")
            else:
                logger.debug(f"runway lights no need to restore ({currlevel} vs. {self.runway_level_original})")

    @property
    def rabbitMode(self) -> RABBIT_MODE:
        return self._rabbit_mode

    @rabbitMode.setter
    def rabbitMode(self, mode: RABBIT_MODE):
        # Need to add a function to NOT change rabbit too often, once every 10 secs. is a minimum
        if not self.hasRabbit():
            return
        if self.rabbitMode == mode:
            return
        if not self.may_rabbit_autotune:
            logger.debug(f"rabbit adjustment not permitted ({self.reason})")
            return
        now = datetime.now()
        delay = (now - self.last_updated).total_seconds()
        if not self.manual_mode and delay < MAX_UPDATE_FREQUENCY:
            logger.debug(f"must wait {round(MAX_UPDATE_FREQUENCY - delay, 2)} seconds before changing rabbit")
            return

        self._rabbit_mode = mode
        self.last_updated = now
        logger.debug(f"rabbit mode set to {mode}")

        length, speed, ahead = self.newRabbitParameters(mode)
        # self.resetRabbit()  # moved to rabbit()
        self.changeRabbit(length=length, duration=speed, ahead=ahead)
        logger.info(f"mode: {mode}: {length} lights, {round(speed, 2)}secs (ahead={self.num_lights_ahead} lights)")

    @property
    def may_rabbit_autotune(self) -> bool:
        return self._may_adjust_rabbit

    def allowRabbitAutotune(self, reason: str = ""):
        self._may_adjust_rabbit = True
        self.reason = reason
        logger.debug(f"rabbit adjustment authorized (reason {reason})")

    def disallowRabbitAutotune(self, reason: str = ""):
        self._may_adjust_rabbit = False
        self.reason = reason
        logger.debug(f"rabbit adjustment not permitted (reason {reason})")

    def manualRabbitMode(self, mode: RABBIT_MODE):
        self.manual_mode = True
        logger.debug(f"manual rabbit mode {mode}")
        self.rabbitMode = mode

    def automaticRabbitMode(self):
        self.manual_mode = False
        logger.debug("rabbit mode automagic")

    def adjustRabbit(self, flightloop, closestLight):
        # Important note:
        # In planeFLCB(), if we are closing to a STOP, the following is set:
        #   self.rabbitMode = RABBIT_MODE.SLOWEST
        # If we are not close to a stop, here we are to check for turns.
        #
        # logger.debug("adjusting rabbit")
        # if not self.hasRabbit():
        #     logger.debug("..no rabbit")
        #     return

        # I. Collect information
        # 1. Distance to next vertex (= distance to next potential turn)
        aircraft = flightloop.ftg.aircraft
        position = aircraft.position()
        acf_speed = aircraft.speed()

        route = self.route
        light = self.lights[closestLight]
        next_vertex = light.edgeIndex + 1
        if next_vertex >= len(route.route):  # end of route
            next_vertex = len(route.route) - 1
            logger.info("reached end of route")
        nextvtxid = route.route[next_vertex]
        nextvtx = route.graph.get_vertex(nextvtxid)

        # 2. distance to that next vertex and turn at that vertex
        dist_from_acf_to_next_vtx = distance(Point(lat=position[0], lon=position[1]), nextvtx)

        if round(self.last_dist_from_acf_to_next_vtx, 1) == round(dist_from_acf_to_next_vtx, 1):  # not moved
            msg = "stopped"
            if self.old_msg != msg:
                logger.debug(msg)
                self.old_msg = msg
            return

        self.last_dist_from_acf_to_next_vtx = dist_from_acf_to_next_vtx
        turn = route.turns[light.edgeIndex]

        # 3. current speed
        acf_move = acf_speed * flightloop.lastIter

        # logger.debug(f"closest light: vertex index {light.edgeIndex}, next vertex={nextvtx}, distance={round(dist, 1)}, turn={round(turn, 0)}, speed={round(speed, 1)}")
        # logger.debug(f"start turn={round(turn, 0)} at {round(dist, 1)}m, current speed={round(speed, 1)}")

        # From observation/experience:
        # Taxi very fast> 15 m/s
        # Taxi fast=12 m/s
        # Taxi cautious = 6m/s
        # Turn (90°): 3-4 m/s
        # Brake: 12m/s to 3: 100 m with A321, 200m with A330
        # We decide:
        # Turn < 15°, speed "cautious"
        # Turn > 15°, speed "turn"
        #
        # 4. Find next "significant" turn of more than TURN_LIMIT
        # following is precomputed once and for all in mkDistToBrake() (.dtb[<route-vertex-index>])
        # dist2 = dist_from_acf_to_next_vtx
        # dist_before2 = dist2
        TURN_LIMIT = 10.0  # °, below this, it is not considered a turn, just a small break in an almost straight line

        idx = next_vertex
        while abs(turn) < TURN_LIMIT and idx < len(route.turns):
            turn = route.turns[idx]
            # dist_before2 = dist2
            # dist2 = dist2 + route.edges[idx].cost
            idx = idx + 1
        if idx >= len(route.route):  # end of route
            idx = len(route.route) - 1
            logger.info("reached end of route")

        # logger.debug(f"current vertex={light.edgeIndex}, distance to next vertex {idx}: {round(dist_from_acf_to_next_vtx, 1)}m")
        # logger.debug(f"at vertext {idx}: turn={round(route.turns[idx], 1)} DEG")
        dist_from_next_vtx_to_next_turn = 0 if abs(route.turns[next_vertex]) > TURN_LIMIT else route.dtb[next_vertex]
        # next_turn_vertex_index = next_vertex if abs(route.turns[next_vertex]) > TURN_LIMIT else route.dtb_at[next_vertex]
        # could also be route.dtb_at[light.edgeIndex]
        # logger.debug(f"at vertext {idx}: distance to add to next turn={round(dist_from_next_vtx_to_next_turn, 1)}m")

        dist_before = dist_from_acf_to_next_vtx + dist_from_next_vtx_to_next_turn
        flightloop.dist_to_next_turn = dist_before  # for hud, temporarily
        flightloop.dist_from_next_vtx_to_next_turn = dist_before  # for hud, temporarily
        taxi_speed = max(acf_speed, aircraft.avgTaxiSpeed())  # m/s
        time_to_next_vertex = dist_from_acf_to_next_vtx / taxi_speed

        # logger.debug(f"acf speed={round(acf_speed, 1)}, moved {round(acf_move, 1)}m during last iteration ({self.lastIter} secs)")
        # logger.debug(f"at index {light.edgeIndex}, next turn at index {idx-1}, {round(turn)}D at {round(dist_before, 1)}m")
        # logger.debug(f"dist to next vertex {next_vertex}: {round(dist_from_acf_to_next_vtx, 1)}m, dist from next_vertex to next turn: {round(dist_from_next_vtx_to_next_turn, 1)}m")

        # dist to next vertex + remaining at next vertex = total left
        flightloop.remaining_dist = dist_from_acf_to_next_vtx + route.dleft[next_vertex]
        # logger.debug(f"remaining dist to {next_vertex}: nxt {round(dist_from_acf_to_next_vtx, 1)}m + end {round(route.dleft[next_vertex], 1)}m = {round(self.remaining_dist, 1)}m")

        flightloop.remaining_time = time_to_next_vertex + route.tleft[next_vertex] + 30
        # logger.debug(
        #     f"remaining time to {next_vertex}: nxt {round(time_to_next_vertex, 1)}sec + end {round(route.tleft[next_vertex], 1)}sec + mgn 30sec = {round(self.remaining_time, 1)}sec"
        # )

        # logger.debug(f"next turn index control next_turn_vertex_index={next_turn_vertex_index}, dtb_at[light.edgeIndex]={route.dtb_at[light.edgeIndex]}, idx={idx-1} (computed)")

        # logical controls
        # 1. dist to next turn + remaining at turn = total left
        # logger.debug(f"remaining dist: nxt turn at index {idx-1} {round(dist_before, 1)}m + end {round(route.dleft[idx-1], 1)}m = {round(dist_before + route.dleft[idx-1], 1)}m")

        # logger.debug(f"total d={round(self.total_dist, 1)}m, t={round(self.total_time, 1)}s ({minsec(self.total_time)})")

        # precompute for hud
        flightloop.is_late = flightloop.late(t0=flightloop.remaining_time)  # will display original estimated vs new estimate
        flightloop.remaining = f"{round(flightloop.remaining_dist):4d}m, {minsec(flightloop.remaining_time)}"
        # logger.debug(f"remaining: {round(self.remaining_dist, 1)}m, {round(self.remaining_time/60)}min, {'(late)' if self.is_late else '(on time)'}")
        # logger.debug(f"{self.remaining}")

        if not self.may_rabbit_autotune:
            logger.debug(f"..autotune not permitted ({self.reason})")
            return

        # II. From distance to turn, and angle of turn, assess situation
        # II.1  determine target speed (range)
        SMALL_TURN_LIMIT = 15.0  # °, below this, it is a small turn, recommended to slow down a bit but not too much
        MOVEIT_DIST = 400.0  # m no reason to not go fast
        SPEED_DELTA = 4.0  # in m/s, should may be a % of average range speed

        taxi_speed_ranges = aircraft.taxiSpeedRanges()
        braking_distance = aircraft.brakingDistance()  # m should be a function of acf mass/type and current speed

        target = taxi_speed_ranges[TAXI_SPEED.MED]  # target speed range
        comment = "continue"

        if dist_before < braking_distance:
            if abs(turn) < SMALL_TURN_LIMIT:
                comment = "small turn at braking distance, caution"
                target = taxi_speed_ranges[TAXI_SPEED.CAUTION]
            else:
                comment = "turn at braking distance"
                target = taxi_speed_ranges[TAXI_SPEED.TURN]
        elif dist_before > MOVEIT_DIST:
            comment = "no turn before large distance, move it"
            target = taxi_speed_ranges[TAXI_SPEED.FAST]

        # II.2 adjust rabbit mode from current speed to target speed range
        advise = "on target"  # ..within range, mode = normal/medium
        mode = RABBIT_MODE.MED

        speed_range = target
        if acf_speed < AIRCRAFT_STOPPED_SPEED:  # m/s
            advise = f"probably stopped ({round(acf_speed, 1)}m/s < {AIRCRAFT_STOPPED_SPEED})"
        elif acf_speed < speed_range[0]:
            delta = speed_range[0] - acf_speed
            if delta > SPEED_DELTA:
                mode = RABBIT_MODE.FASTEST
                advise = "really too slow, accelerate"
            else:
                mode = RABBIT_MODE.FASTER
                advise = "too slow, accelerate"
        elif acf_speed > speed_range[1]:
            delta = acf_speed - speed_range[1]
            if delta > SPEED_DELTA:
                mode = RABBIT_MODE.SLOWEST
                advise = "really too fast, brake"
            else:
                mode = RABBIT_MODE.SLOWER
                advise = "too fast, brake"

        msg = f"acf speed={round(acf_speed, 1)}, target={target}; rabbit mode={self.rabbitMode}, recommanded={mode} ({comment}, {advise})"
        if msg != self.old_msg2:
            logger.debug(msg)
            self.old_msg2 = msg

        try:
            if self.rabbitMode != mode:
                logger.info(msg)
                self.rabbitMode = mode
        except:
            logger.error("set rabbitMode", exc_info=True)

    def rabbit(self):
        if not self.rabbitCanRun:
            return 10  # checks 10 seconds later

        def restore(strt, sq, rn):
            if self.num_rabbit_lights == 0:
                return  # nothing to restore if no rabbit
            prev = strt + ((sq - 1) % self.num_rabbit_lights)
            if prev < rn:
                self.lights[prev].on()

        start = self.newLastLit

        if self.new_num_rabbit_lights != self.num_rabbit_lights or self.new_num_lights_ahead != self.num_lights_ahead:
            logger.debug(f"adjustment: rabbit #lights: {self.num_rabbit_lights}->{self.new_num_rabbit_lights}, #ahead: {self.num_lights_ahead}->{self.new_num_lights_ahead}")
            self.resetRabbit()
            self.num_rabbit_lights = self.new_num_rabbit_lights
            self.num_lights_ahead = self.new_num_lights_ahead

        if self.new_rabbit_duration != self.rabbit_duration:  # no reset necessary, just logging info
            logger.debug(f"adjustment: rabbit speed: {round(self.rabbit_duration, 3)}->{round(self.new_rabbit_duration, 3)}")
            self.rabbit_duration = self.new_rabbit_duration

        rabbitNose = self.nextStop()

        if start != self.oldStart:  # restore previous but with old start
            # restore(self.oldStart, self.rabbitIdx, rabbitNose)
            self.oldStart = start
            if start > 0:  # can't be.
                self.offToIndex(start - 1)

            if self.num_lights_ahead > 0 and self.hasLight:
                # we need to turn lights on ahead of rabbit
                wishidx = start + self.num_rabbit_lights + self.num_lights_ahead
                if wishidx < rabbitNose:
                    self.onToIndex(wishidx)
                else:
                    self.onToIndex(rabbitNose)
                    # there might be a stop bar...
                    if len(self.stopbars) > 0 and self.currentSegment < len(self.stopbars):  # there might be more green lights after the last stopbars
                        sb = self.stopbars[self.currentSegment]
                        for redlight in sb.lights:
                            redlight.on()
                        # map(lambda x: x.on(self.stp_light_obj), sbend.lights)
                        logger.debug(f"light ahead: instanciate stop bar at segment {self.currentSegment}: done")

        else:  # restore previous
            restore(start, self.rabbitIdx, rabbitNose)

        if self.num_rabbit_lights > 0:
            curr = start + (self.rabbitIdx % self.num_rabbit_lights)
            if curr < rabbitNose:
                # self.lights[curr].off()
                self.pulse(self.lights[curr])

        self.rabbitIdx += 1

        return -self.rabbit_duration

    # SHOW TAXIWAY NETWORK
    #
    def showAll(self, airport):
        def showSegment(s, cnt):
            brng = s.bearing()

            # light at start of segment
            self.lights.append(Light(LIGHT_TYPE.DEFAULT, s.start, brng, cnt))
            cnt += 1

            step = max(self.distance_between_taxiway_lights, HARDCODED_MIN_DISTANCE)
            dist = step
            while dist < s.length():
                pos = destination(s.start, brng, dist)
                self.lights.append(Light(LIGHT_TYPE.DEFAULT, pos, brng, cnt))
                cnt += 1
                dist += step

            # light at end of segment
            self.lights.append(Light(LIGHT_TYPE.DEFAULT, s.end, brng, cnt))
            cnt += 1
            return cnt

        lightcount = 0
        for e in airport.graph.edges_arr:
            lightcount = showSegment(e, lightcount)

        # Lights up a segment of lights between 2 stop bars
        if not self.lightTypes:
            if not self.loadObjects():
                return Error("Could not load light objects.")

        if not self.xyzPlaced:  # do it once and for all. Lights rarely move.
            if not self.placeLights():
                return Error("Could not place light objects.")

        for light in self.lights:
            light.on()

        return lightcount
