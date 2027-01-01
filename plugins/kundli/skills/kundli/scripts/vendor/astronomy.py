#!/usr/bin/env python3
#
#    MIT License
#
#    Copyright (c) 2019-2023 Don Cross <cosinekitty@gmail.com>
#
#    Permission is hereby granted, free of charge, to any person obtaining a copy
#    of this software and associated documentation files (the "Software"), to deal
#    in the Software without restriction, including without limitation the rights
#    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
#    copies of the Software, and to permit persons to whom the Software is
#    furnished to do so, subject to the following conditions:
#
#    The above copyright notice and this permission notice shall be included in all
#    copies or substantial portions of the Software.
#
#    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
#    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
#    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
#    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
#    SOFTWARE.
#
"""Astronomy Engine by Don Cross

See the GitHub project page for full documentation, examples,
and other information:

https://github.com/cosinekitty/astronomy

"""

# Modified for the kundli plugin: functions this plugin does not use were removed. The rest is unchanged.
# Full library: https://github.com/cosinekitty/astronomy

import math
import datetime
import enum
import re
import abc
from typing import Any, List, Tuple, Optional, Union, Callable, Dict

def _cdiv(numer: int, denom: int) -> int:
    '''Divide negative numbers the same way C does: rounding toward zero, not down.'''
    sign = -1 if (numer * denom) < 0 else +1
    return sign * (abs(numer) // abs(denom))

KM_PER_AU = 1.4959787069098932e+8   #<const> The number of kilometers per astronomical unit.
C_AUDAY   = 173.1446326846693       #<const> The speed of light expressed in astronomical units per day.

_RAD2HOUR  =  3.819718634205488         # 12/pi = factor to convert radians to sidereal hours
_HOUR2RAD  =  0.2617993877991494365     # pi/12 = factor to convert sidereal hours to radians
_DAYS_PER_TROPICAL_YEAR = 365.24217
_PI2 = 2.0 * math.pi
_EPOCH = datetime.datetime(2000, 1, 1, 12)
_ASEC360 = 1296000.0
_ASEC2RAD = 4.848136811095359935899141e-6
_ARC = 3600.0 * 180.0 / math.pi     # arcseconds per radian
_ANGVEL = 7.2921150e-5
_SECONDS_PER_DAY = 24.0 * 3600.0
_SOLAR_DAYS_PER_SIDEREAL_DAY = 0.9972695717592592
_REFRACTION_NEAR_HORIZON = 34.0 / 60.0

_SUN_RADIUS_KM = 695700.0
_SUN_RADIUS_AU  = _SUN_RADIUS_KM / KM_PER_AU

_EARTH_FLATTENING = 0.996647180302104
_EARTH_FLATTENING_SQUARED = _EARTH_FLATTENING ** 2
_EARTH_EQUATORIAL_RADIUS_KM = 6378.1366
_EARTH_EQUATORIAL_RADIUS_AU = _EARTH_EQUATORIAL_RADIUS_KM / KM_PER_AU

_MOON_EQUATORIAL_RADIUS_KM = 1738.1
_MOON_EQUATORIAL_RADIUS_AU = (_MOON_EQUATORIAL_RADIUS_KM / KM_PER_AU)
_EARTH_MOON_MASS_RATIO = 81.30056

#
#    Masses of the Sun and outer planets, used for:
#    (1) Calculating the Solar System Barycenter
#    (2) Integrating the movement of Pluto
#
#    https://web.archive.org/web/20120220062549/http://iau-comm4.jpl.nasa.gov/de405iom/de405iom.pdf
#
#    Page 10 in the above document describes the constants used in the DE405 ephemeris.
#    The following are G*M values (gravity constant * mass) in [au^3 / day^2].
#    This side-steps issues of not knowing the exact values of G and masses M[i];
#    the products GM[i] are known extremely accurately.
#
_SUN_GM     = 0.2959122082855911e-03
_JUPITER_GM = 0.2825345909524226e-06
_SATURN_GM  = 0.8459715185680659e-07
_URANUS_GM  = 0.1292024916781969e-07
_NEPTUNE_GM = 0.1524358900784276e-07


@enum.unique
class _PrecessDir(enum.Enum):
    From2000 = 0
    Into2000 = 1

def _LongitudeOffset(diff: float) -> float:
    offset: float = diff
    while offset <= -180.0:
        offset += 360.0
    while offset > 180.0:
        offset -= 360.0
    return offset


def DeltaT_EspenakMeeus(ut: float) -> float:
    """The default Delta T function used by Astronomy Engine.

    Espenak and Meeus use a series of piecewise polynomials to
    approximate DeltaT of the Earth in their "Five Millennium Canon of Solar Eclipses".
    See: https://eclipse.gsfc.nasa.gov/SEhelp/deltatpoly2004.html
    This is the default Delta T function used by Astronomy Engine.

    Parameters
    ----------
    ut: float
        The floating point number of days since noon UTC on January 1, 2000.

    Returns
    -------
    float
        The estimated difference TT-UT on the given date, expressed in seconds.
    """
    # Fred Espenak writes about Delta-T generically here:
    # https://eclipse.gsfc.nasa.gov/SEhelp/deltaT.html
    # https://eclipse.gsfc.nasa.gov/SEhelp/deltat2004.html
    # He provides polynomial approximations for distant years here:
    # https://eclipse.gsfc.nasa.gov/SEhelp/deltatpoly2004.html
    # They start with a year value 'y' such that y=2000 corresponds
    # to the UTC Date 15-January-2000. Convert difference in days
    # to mean tropical years.

    y = 2000 + ((ut - 14) / _DAYS_PER_TROPICAL_YEAR)

    if y < -500:
        u = (y - 1820) / 100
        return -20 + (32 * u*u)

    if y < 500:
        u = y / 100
        u2 = u*u; u3 = u*u2; u4 = u2*u2; u5 = u2*u3; u6 = u3*u3
        return 10583.6 - 1014.41*u + 33.78311*u2 - 5.952053*u3 - 0.1798452*u4 + 0.022174192*u5 + 0.0090316521*u6

    if y < 1600:
        u = (y - 1000) / 100
        u2 = u*u; u3 = u*u2; u4 = u2*u2; u5 = u2*u3; u6 = u3*u3
        return 1574.2 - 556.01*u + 71.23472*u2 + 0.319781*u3 - 0.8503463*u4 - 0.005050998*u5 + 0.0083572073*u6

    if y < 1700:
        u = y - 1600
        u2 = u*u; u3 = u*u2
        return 120 - 0.9808*u - 0.01532*u2 + u3/7129.0

    if y < 1800:
        u = y - 1700
        u2 = u*u; u3 = u*u2; u4 = u2*u2
        return 8.83 + 0.1603*u - 0.0059285*u2 + 0.00013336*u3 - u4/1174000

    if y < 1860:
        u = y - 1800
        u2 = u*u; u3 = u*u2; u4 = u2*u2; u5 = u2*u3; u6 = u3*u3; u7 = u3*u4
        return 13.72 - 0.332447*u + 0.0068612*u2 + 0.0041116*u3 - 0.00037436*u4 + 0.0000121272*u5 - 0.0000001699*u6 + 0.000000000875*u7

    if y < 1900:
        u = y - 1860
        u2 = u*u; u3 = u*u2; u4 = u2*u2; u5 = u2*u3
        return 7.62 + 0.5737*u - 0.251754*u2 + 0.01680668*u3 - 0.0004473624*u4 + u5/233174

    if y < 1920:
        u = y - 1900
        u2 = u*u; u3 = u*u2; u4 = u2*u2
        return -2.79 + 1.494119*u - 0.0598939*u2 + 0.0061966*u3 - 0.000197*u4

    if y < 1941:
        u = y - 1920
        u2 = u*u; u3 = u*u2
        return 21.20 + 0.84493*u - 0.076100*u2 + 0.0020936*u3

    if y < 1961:
        u = y - 1950
        u2 = u*u; u3 = u*u2
        return 29.07 + 0.407*u - u2/233 + u3/2547

    if y < 1986:
        u = y - 1975
        u2 = u*u; u3 = u*u2
        return 45.45 + 1.067*u - u2/260 - u3/718

    if y < 2005:
        u = y - 2000
        u2 = u*u; u3 = u*u2; u4 = u2*u2; u5 = u2*u3
        return 63.86 + 0.3345*u - 0.060374*u2 + 0.0017275*u3 + 0.000651814*u4 + 0.00002373599*u5

    if y < 2050:
        u = y - 2000
        return 62.92 + 0.32217*u + 0.005589*u*u

    if y < 2150:
        u = (y-1820)/100
        return -20 + 32*u*u - 0.5628*(2150 - y)

    # all years after 2150
    u = (y - 1820) / 100
    return -20 + (32 * u*u)


_DeltaT = DeltaT_EspenakMeeus


def _TerrestrialTime(ut: float) -> float:
    return ut + _DeltaT(ut) / 86400.0

def _UniversalTime(tt: float) -> float:
    # This is the inverse function of _TerrestrialTime.
    # This is an iterative numerical solver, but because
    # the relationship between UT and TT is almost perfectly linear,
    # it converges extremely fast (never more than 3 iterations).
    dt = _TerrestrialTime(tt) - tt      # first approximation of dt = tt - ut
    while True:
        ut = tt - dt
        tt_check = _TerrestrialTime(ut)
        err = tt_check - tt
        if abs(err) < 1.0e-12:
            return ut
        dt += err

_TimeRegex = re.compile(r'^([\+\-]?[0-9]+)-([0-9]{2})-([0-9]{2})(T([0-9]{2}):([0-9]{2})(:([0-9]{2}(\.[0-9]+)?))?Z)?$')

class Time:
    """Represents a date and time used for performing astronomy calculations.

    All calculations performed by Astronomy Engine are based on
    dates and times represented by `Time` objects.

    Parameters
    ----------
    ut : float
        UT1/UTC number of days since noon on January 1, 2000.
        See the `ut` attribute of this class for more details.

    Attributes
    ----------
    ut : float
        The floating point number of days of Universal Time since noon UTC January 1, 2000.
        Astronomy Engine approximates UTC and UT1 as being the same thing, although they are
        not exactly equivalent; UTC and UT1 can disagree by up to 0.9 seconds.
        This approximation is sufficient for the accuracy requirements of Astronomy Engine.
        Universal Time Coordinate (UTC) is the international standard for legal and civil
        timekeeping and replaces the older Greenwich Mean Time (GMT) standard.
        UTC is kept in sync with unpredictable observed changes in the Earth's rotation
        by occasionally adding leap seconds as needed.
        UT1 is an idealized time scale based on observed rotation of the Earth, which
        gradually slows down in an unpredictable way over time, due to tidal drag by the Moon and Sun,
        large scale weather events like hurricanes, and internal seismic and convection effects.
        Conceptually, UT1 drifts from atomic time continuously and erratically, whereas UTC
        is adjusted by a scheduled whole number of leap seconds as needed.
        The value in `ut` is appropriate for any calculation involving the Earth's rotation,
        such as calculating rise/set times, culumination, and anything involving apparent
        sidereal time.
        Before the era of atomic timekeeping, days based on the Earth's rotation
        were often known as *mean solar days*.
    tt : float
        Terrestrial Time days since noon on January 1, 2000.
        Terrestrial Time is an atomic time scale defined as a number of days since noon on January 1, 2000.
        In this system, days are not based on Earth rotations, but instead by
        the number of elapsed [SI seconds](https://physics.nist.gov/cuu/Units/second.html)
        divided by 86400. Unlike `ut`, `tt` increases uniformly without adjustments
        for changes in the Earth's rotation.
        The value in `tt` is used for calculations of movements not involving the Earth's rotation,
        such as the orbits of planets around the Sun, or the Moon around the Earth.
        Historically, Terrestrial Time has also been known by the term *Ephemeris Time* (ET).
    """
    def __init__(self, ut : Union[float, str], tt: Optional[float] = None):
        if isinstance(ut, str):
            # Undocumented hack, to make repr(time) reversible.
            other = Time.Parse(ut)
            self.ut: float = other.ut
            self.tt: float = other.tt
        else:
            self.ut = ut
            if tt is None:
                self.tt = _TerrestrialTime(ut)
            else:
                self.tt = tt
        self._et: Optional[_e_tilt] = None     # lazy-cache for earth tilt
        self._st: Optional[float] = None       # lazy-cache for sidereal time

    @staticmethod
    def FromTerrestrialTime(tt: float) -> "Time":
        """Creates a #Time object from a Terrestrial Time day value.

        Parameters
        ----------
        tt : float
            The number of days after the J2000 epoch.

        Returns
        -------
        Time
        """
        return Time(_UniversalTime(tt), tt)

    @staticmethod
    def Parse(text: str) -> "Time":
        """Creates a #Time object from a string of the form 'yyyy-mm-ddThh:mm:ss.sssZ'

        Parses a UTC date and time from a string and returns a #Time object.
        Permits a subset of ISO 8601 format.
        The year, month, and day are required.
        Hours, minutes, seconds, and fractions of a second are optional.
        If time is specified, there must be a 'T' between the date and the time
        and a 'Z' at the end of the time.

        Parameters
        ----------
        text : string
            A string of the following formats:
            `yyyy-mm-dd`
            `yyyy-mm-ddThh:mmZ`
            `yyyy-mm-ddThh:mm:ssZ`
            `yyyy-mm-ddThh:mm:ss.sssZ`

        Returns
        -------
        Time
        """
        m = _TimeRegex.match(text)
        if m is None:
            raise DateTimeFormatError(text)
        year = int(m.group(1))
        month = int(m.group(2))
        if not (1 <= month <= 12):
            raise DateTimeFormatError(text)
        day = int(m.group(3))
        if not (1 <= day <= 31):
            raise DateTimeFormatError(text)
        hour = int(m.group(5) or '0')
        if not (0 <= hour <= 23):
            raise DateTimeFormatError(text)
        minute = int(m.group(6) or '0')
        if not (0 <= minute <= 59):
            raise DateTimeFormatError(text)
        second = float(m.group(8) or '0')
        if not (0.0 <= second < 60.0):
            raise DateTimeFormatError(text)
        return Time.Make(year, month, day, hour, minute, second)

    @staticmethod
    def Make(year: int, month: int, day: int, hour: int, minute: int, second: float) -> "Time":
        """Creates a #Time object from a UTC calendar date and time.

        Parameters
        ----------
        year : int
            The UTC year value, e.g. 2019.
        month : int
            The UTC month in the range 1..12.
        day : int
            The UTC day of the month, in the range 1..31.
        hour : int
            The UTC hour, in the range 0..23.
        minute : int
            The UTC minute, in the range 0..59.
        second : float
            The real-valued UTC second, in the range [0, 60).

        Returns
        -------
        Time
        """
        # This formula is adapted from NOVAS C 3.1 function julian_date().
        y = int(year)
        m = int(month)
        d = int(day)
        f = (14 - m) // 12
        y2000 = (
            (d - 365972956)
            + _cdiv(1461 * (y + 1000000 - f), 4)
            + _cdiv(367 * (m - 2 + f*12), 12)
            - _cdiv(3 * _cdiv(y + 1000100 - f, 100), 4)
        )
        ut = (y2000 - 0.5) + (hour / 24.0) + (minute / 1440.0) + (second / 86400.0)
        return Time(ut)

    @staticmethod
    def Now() -> "Time":
        """Returns the computer's current date and time in the form of a #Time object.

        Uses the computer's system clock to find the current UTC date and time.
        Converts that date and time to a #Time value and returns the result.
        Callers can pass this value to other Astronomy Engine functions to
        calculate current observational conditions.

        Returns
        -------
        Time
        """
        ut = (datetime.datetime.utcnow() - _EPOCH).total_seconds() / 86400.0
        return Time(ut)

    def AddDays(self, days: float) -> "Time":
        """Calculates the sum or difference of a #Time with a specified real-valued number of days.

        Sometimes we need to adjust a given #Time value by a certain amount of time.
        This function adds the given real number of days in `days` to the date and time
        in the calling object.

        More precisely, the result's Universal Time field `ut` is exactly adjusted by `days`
        and the Terrestrial Time field `tt` is adjusted for the resulting UTC date and time,
        using a best-fit piecewise polynomial model devised by
        [Espenak and Meeus](https://eclipse.gsfc.nasa.gov/SEhelp/deltatpoly2004.html).

        The value of the calling object is not modified. This function creates a brand new
        #Time object and returns it.

        Parameters
        ----------
        days : float
            A floating point number of days by which to adjust `time`.
            May be negative, 0, or positive.

        Returns
        -------
        Time
        """
        return Time(self.ut + days)

    def __repr__(self) -> str:
        return 'Time(\'' + str(self) + '\')'

    def __str__(self) -> str:
        (year, month, day, hour, minute, second) = self.Calendar()
        millis = max(0, min(59999, int(math.floor(1000.0 * second))))
        if year < 0:
            text = '-{:06d}'.format(-year)
        elif year <= 9999:
            text = '{:04d}'.format(year)
        else:
            text = '+{:06d}'.format(year)
        text += '-{:02d}-{:02d}T{:02d}:{:02d}:{:02d}.{:03d}Z'.format(month, day, hour, minute, millis // 1000, millis % 1000)
        return text

    def Calendar(self) -> Tuple[int, int, int, int, int, float]:
        """Returns a tuple of the form (year, month, day, hour, minute, second).

        This is a convenience method for converting a `Time` value into
        its Gregorian calendar date/time representation.
        Unlike the built-in `datetime` class, this method can represent
        dates over a nearly 2 million year range: the years -999999 to +999999.
        """
        # Adapted from the NOVAS C 3.1 function cal_date().
        # [Don Cross - 2023-02-25] Fixed to handle a much wider range of years.
        djd = self.ut + 2451545.5
        jd = int(math.floor(djd))
        x = 24.0 * math.fmod(djd, 1.0)
        if x < 0.0:
            x += 24.0
        hour = int(x)
        x = 60.0 * math.fmod(x, 1.0)
        minute = int(x)
        second = 60.0 * math.fmod(x, 1.0)
        c = 2500
        k = jd + (68569 + c*146097)
        n = _cdiv(4*k, 146097)
        k = k - _cdiv(146097*n + 3, 4)
        m = _cdiv(4000*(k+1), 1461001)
        k = k - _cdiv(1461 * m, 4) + 31
        month = _cdiv(80 * k, 2447)
        day = k - _cdiv(2447 * month, 80)
        k = _cdiv(month, 11)
        month = month + 2 - 12 * k
        year = 100 * (n - 49) + m + k - c*400
        return (year, month, day, hour, minute, second)

    def Utc(self) -> datetime.datetime:
        """Returns the UTC date and time as a `datetime` object.

        Uses the standard [`datetime`](https://docs.python.org/3/library/datetime.html) class
        to represent the date and time in this Time object.

        Returns
        -------
        datetime
        """
        return _EPOCH + datetime.timedelta(days=self.ut)

    def _etilt(self) -> "_e_tilt":
        # Calculates precession and nutation of the Earth's axis.
        # The calculations are very expensive, so lazy-evaluate and cache
        # the result inside this Time object.
        if self._et is None:
            self._et = _e_tilt(self)
        return self._et

    def __lt__(self, other: "Time") -> bool:
        return self.tt < other.tt

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Time):
            return NotImplemented
        return self.tt == other.tt

    def __le__(self, other: "Time") -> bool:
        return self.tt <= other.tt

    def __ne__(self, other: object) -> bool:
        if not isinstance(other, Time):
            return NotImplemented
        return self.tt != other.tt

    def __gt__(self, other: "Time") -> bool:
        return self.tt > other.tt

    def __ge__(self, other: "Time") -> bool:
        return self.tt >= other.tt


class Vector:
    """A Cartesian vector with 3 space coordinates and 1 time coordinate.

    The vector's space coordinates are measured in astronomical units (AU).
    The coordinate system varies and depends on context.
    The vector also includes a time stamp.

    Attributes
    ----------
    x : float
        The x-coordinate of the vector, measured in AU.
    y : float
        The y-coordinate of the vector, measured in AU.
    z : float
        The z-coordinate of the vector, measured in AU.
    t : Time
        The date and time at which the coordinate is valid.
    """
    def __init__(self, x: float, y: float, z: float, t: Time) -> None:
        self.x = x
        self.y = y
        self.z = z
        self.t = t

    def __repr__(self) -> str:
        return 'Vector({}, {}, {}, {})'.format(self.x, self.y, self.z, repr(self.t))

    def Length(self) -> float:
        """Returns the length of the vector in AU."""
        # It would be nice to use math.hypot() here,
        # but before Python 3.8, it only accepts 2 arguments.
        return math.sqrt(self.x**2 + self.y**2 + self.z**2)

    def __add__(self, other: "Vector") -> "Vector":
        return Vector(self.x + other.x, self.y + other.y, self.z + other.z, self.t)

    def __sub__(self, other: "Vector") -> "Vector":
        return Vector(self.x - other.x, self.y - other.y, self.z - other.z, self.t)

    def __neg__(self) -> "Vector":
        return Vector(-self.x, -self.y, -self.z, self.t)

    def __truediv__(self, scalar: float) -> "Vector":
        return Vector(self.x/scalar, self.y/scalar, self.z/scalar, self.t)

    def format(self, coord_format: str) -> str:
        """Returns a custom format string representation of the vector."""
        layout = '({:' + coord_format + '}, {:' + coord_format + '}, {:' + coord_format + '}, {})'
        return layout.format(self.x, self.y, self.z, str(self.t))

class StateVector:
    """A combination of a position vector, a velocity vector, and a time.

    The position (x, y, z) is measured in astronomical units (AU).
    The velocity (vx, vy, vz) is measured in AU/day.
    The coordinate system varies and depends on context.
    The state vector also includes a time stamp.

    Attributes
    ----------
    x : float
        The x-coordinate of the position, measured in AU.
    y : float
        The y-coordinate of the position, measured in AU.
    z : float
        The z-coordinate of the position, measured in AU.
    vx : float
        The x-component of the velocity, measured in AU/day.
    vy : float
        The y-component of the velocity, measured in AU/day.
    vz : float
        The z-component of the velocity, measured in AU/day.
    t : Time
        The date and time at which the position and velocity vectors are valid.
    """
    def __init__(self, x: float, y: float, z: float, vx: float, vy: float, vz: float, t: Time) -> None:
        self.x = x
        self.y = y
        self.z = z
        self.vx = vx
        self.vy = vy
        self.vz = vz
        self.t = t

    def __repr__(self) -> str:
        return 'StateVector(x={}, y={}, z={}, vx={}, vy={}, vz={}, t={})'.format(
            self.x, self.y, self.z,
            self.vx, self.vy, self.vz,
            repr(self.t))

    def __add__(self, other: "StateVector") -> "StateVector":
        return StateVector(
            self.x  + other.x,
            self.y  + other.y,
            self.z  + other.z,
            self.vx + other.vx,
            self.vy + other.vy,
            self.vz + other.vz,
            self.t
        )

    def __sub__(self, other: "StateVector") -> "StateVector":
        return StateVector(
            self.x  - other.x,
            self.y  - other.y,
            self.z  - other.z,
            self.vx - other.vx,
            self.vy - other.vy,
            self.vz - other.vz,
            self.t
        )

    def Position(self) -> Vector:
        """Extracts a position vector from this state vector."""
        return Vector(self.x, self.y, self.z, self.t)

    def Velocity(self) -> Vector:
        """Extracts a velocity vector from this state vector."""
        return Vector(self.vx, self.vy, self.vz, self.t)

@enum.unique
class Body(enum.Enum):
    """The celestial bodies supported by Astronomy Engine calculations.

    Values
    ------
    Invalid: An unknown, invalid, or undefined celestial body.
    Mercury: The planet Mercury.
    Venus: The planet Venus.
    Earth: The planet Earth.
    Mars: The planet Mars.
    Jupiter: The planet Jupiter.
    Saturn: The planet Saturn.
    Uranus: The planet Uranus.
    Neptune: The planet Neptune.
    Pluto: The planet Pluto.
    Sun: The Sun.
    Moon: The Earth's moon.
    EMB: The Earth/Moon Barycenter.
    SSB: The Solar System Barycenter.
    Star1: User-defined star 1.
    Star2: User-defined star 2.
    Star3: User-defined star 3.
    Star4: User-defined star 4.
    Star5: User-defined star 5.
    Star6: User-defined star 6.
    Star7: User-defined star 7.
    Star8: User-defined star 8.
    """
    Invalid = -1
    Mercury = 0
    Venus = 1
    Earth = 2
    Mars = 3
    Jupiter = 4
    Saturn = 5
    Uranus = 6
    Neptune = 7
    Pluto = 8
    Sun = 9
    Moon = 10
    EMB = 11
    SSB = 12
    Star1 = 101
    Star2 = 102
    Star3 = 103
    Star4 = 104
    Star5 = 105
    Star6 = 106
    Star7 = 107
    Star8 = 108


class _StarDef:
    def __init__(self) -> None:
        self.ra = 0.0
        self.dec = 0.0
        self.dist = 0.0     # signals that the star has not yet been defined

_StarTable:List[_StarDef] = [_StarDef() for _ in range(8)]

def _GetStar(body: Body) -> Optional[_StarDef]:
    if Body.Star1.value <= body.value <= Body.Star8.value:
        return _StarTable[int(body.value - Body.Star1.value)]
    return None

def _UserDefinedStar(body: Body) -> Optional[_StarDef]:
    star = _GetStar(body)
    if star and (star.dist > 0.0):
        return star
    return None

class Error(Exception):
    """Indicates an error in an astronomical calculation."""
    def __init__(self, message: str) -> None:
        Exception.__init__(self, message)

class DateTimeFormatError(Error):
    """The syntax of a UTC date/time string was not valid, or it contains invalid values."""
    def __init__(self, text: str) -> None:
        Error.__init__(self, 'The date/time string is not valid: "{}"'.format(text))

class EarthNotAllowedError(Error):
    """The Earth is not allowed as the celestial body in this calculation."""
    def __init__(self) -> None:
        Error.__init__(self, 'The Earth is not allowed as the body.')

class InvalidBodyError(Error):
    """The celestial body is not allowed for this calculation."""
    def __init__(self, body: Body) -> None:
        Error.__init__(self, 'This body is not valid, or is not supported for this calculation: {}'.format(body))

class BadVectorError(Error):
    """A vector magnitude is too small to have a direction in space."""
    def __init__(self) -> None:
        Error.__init__(self, 'Vector is too small to have a direction.')

class InternalError(Error):
    """An internal error occured that should be reported as a bug.

    Indicates an unexpected and unrecoverable condition occurred.
    If you encounter this error using Astronomy Engine, it would be very
    helpful to report it at the [Issues](https://github.com/cosinekitty/astronomy/issues)
    page on GitHub. Please include a copy of the stack trace, along with a description
    of how to reproduce the error. This will help improve the quality of
    Astronomy Engine for everyone! (Thank you in advance from the author.)
    """
    def __init__(self) -> None:
        Error.__init__(self, 'Internal error - please report issue, including stack trace, at https://github.com/cosinekitty/astronomy/issues')

class NoConvergeError(Error):
    """A numeric solver did not converge.

    Indicates that there was a failure of a numeric solver to converge.
    If you encounter this error using Astronomy Engine, it would be very
    helpful to report it at the [Issues](https://github.com/cosinekitty/astronomy/issues)
    page on GitHub. Please include a copy of the stack trace, along with a description
    of how to reproduce the error. This will help improve the quality of
    Astronomy Engine for everyone! (Thank you in advance from the author.)
    """
    def __init__(self) -> None:
        Error.__init__(self, 'Numeric solver did not converge - please report issue at https://github.com/cosinekitty/astronomy/issues')


class Observer:
    """Represents the geographic location of an observer on the surface of the Earth.

    Parameters
    ----------
    latitude : float
        Geographic latitude in degrees north of the equator.
    longitude : float
        Geographic longitude in degrees east of the prime meridian at Greenwich, England.
    height : float
        Elevation above sea level in meters.
    """
    def __init__(self, latitude: float, longitude: float, height: float = 0.0) -> None:
        self.latitude = latitude
        self.longitude = longitude
        self.height = height

    def __repr__(self) -> str:
        return 'Observer(latitude={}, longitude={}, height={})'.format(self.latitude, self.longitude, self.height)

    def __str__(self) -> str:
        text = '('
        text += 'S' if (self.latitude < 0) else 'N'
        text += '{:0.8f}, '.format(abs(self.latitude))
        text += 'W' if (self.longitude < 0) else 'E'
        text += '{:0.8f}, '.format(abs(self.longitude))
        text += '{:0.3f}m'.format(self.height)
        text += ')'
        return text

class RotationMatrix:
    """Contains a rotation matrix that can be used to transform one
    coordinate system into another.

    Parameters
    ----------
    rot : float[3][3]
        A normalized 3x3 rotation matrix.
    """
    def __init__(self, rot: List[List[float]]) -> None:
        self.rot = rot

    def __repr__(self) -> str:
        return 'RotationMatrix({})'.format(self.rot)

class Spherical:
    """Holds spherical coordinates: latitude, longitude, distance.

    Parameters
    ----------
    lat : float
        The latitude angle: -90..+90 degrees.
    lon : float
        The longitude angle: 0..360 degrees.
    dist : float
        Distance in AU.
    """
    def __init__(self, lat: float, lon: float, dist: float) -> None:
        self.lat = lat
        self.lon = lon
        self.dist = dist

    def __repr__(self) -> str:
        return 'Spherical(lat={}, lon={}, dist={})'.format(self.lat, self.lon, self.dist)

class _iau2000b:
    def __init__(self, time: Time) -> None:
        t = time.tt / 36525.0
        elp = math.fmod((1287104.79305 + t*129596581.0481),  _ASEC360) * _ASEC2RAD
        f   = math.fmod((335779.526232 + t*1739527262.8478), _ASEC360) * _ASEC2RAD
        d   = math.fmod((1072260.70369 + t*1602961601.2090), _ASEC360) * _ASEC2RAD
        om  = math.fmod((450160.398036 - t*6962890.5431),    _ASEC360) * _ASEC2RAD

        sarg = math.sin(om)
        carg = math.cos(om)
        dp = (-172064161.0 - 174666.0*t)*sarg + 33386.0*carg
        de = (92052331.0 + 9086.0*t)*carg + 15377.0*sarg

        arg = 2.0*(f - d + om)
        sarg = math.sin(arg)
        carg = math.cos(arg)
        dp += (-13170906.0 - 1675.0*t)*sarg - 13696.0*carg
        de += (5730336.0 - 3015.0*t)*carg - 4587.0*sarg

        arg = 2.0*(f + om)
        sarg = math.sin(arg)
        carg = math.cos(arg)
        dp += (-2276413.0 - 234.0*t)*sarg + 2796.0*carg
        de += (978459.0 - 485.0*t)*carg + 1374.0*sarg

        arg = 2.0*om
        sarg = math.sin(arg)
        carg = math.cos(arg)
        dp += (2074554.0 + 207.0*t)*sarg - 698.0*carg
        de += (-897492.0 + 470.0*t)*carg - 291.0*sarg

        sarg = math.sin(elp)
        carg = math.cos(elp)
        dp += (1475877.0 - 3633.0*t)*sarg + 11817.0*carg
        de += (73871.0 - 184.0*t)*carg - 1924.0*sarg

        self.dpsi = -0.000135 + (dp * 1.0e-7)
        self.deps = +0.000388 + (de * 1.0e-7)

def _mean_obliq(tt: float) -> float:
    t = tt / 36525
    asec = (
        (((( -  0.0000000434   * t
             -  0.000000576  ) * t
             +  0.00200340   ) * t
             -  0.0001831    ) * t
             - 46.836769     ) * t + 84381.406
    )
    return asec / 3600.0

class _e_tilt:
    def __init__(self, time: Time) -> None:
        e = _iau2000b(time)
        self.dpsi = e.dpsi
        self.deps = e.deps
        self.mobl = _mean_obliq(time.tt)
        self.tobl = self.mobl + (e.deps / 3600.0)
        self.tt = time.tt
        self.ee = e.dpsi * math.cos(math.radians(self.mobl)) / 15.0

def _obl_ecl2equ_vec(obl_deg: float, ecl: List[float]) -> List[float]:
    obl_rad = math.radians(obl_deg)
    cos_obl = math.cos(obl_rad)
    sin_obl = math.sin(obl_rad)
    return [
        ecl[0],
        ecl[1]*cos_obl - ecl[2]*sin_obl,
        ecl[1]*sin_obl + ecl[2]*cos_obl
    ]

def _ecl2equ_vec(time: Time, ecl: List[float]) -> List[float]:
    return _obl_ecl2equ_vec(_mean_obliq(time.tt), ecl)

def _precession_rot(time: Time, direction: _PrecessDir) -> RotationMatrix:
    eps0 = 84381.406
    t = time.tt / 36525

    psia  = (((((-    0.0000000951  * t
                 +    0.000132851 ) * t
                 -    0.00114045  ) * t
                 -    1.0790069   ) * t
                 + 5038.481507    ) * t)

    omegaa = (((((+   0.0000003337  * t
                 -    0.000000467 ) * t
                 -    0.00772503  ) * t
                 +    0.0512623   ) * t
                 -    0.025754    ) * t + eps0)

    chia  = (((((-    0.0000000560  * t
                 +    0.000170663 ) * t
                 -    0.00121197  ) * t
                 -    2.3814292   ) * t
                 +   10.556403    ) * t)

    eps0 *= _ASEC2RAD
    psia *= _ASEC2RAD
    omegaa *= _ASEC2RAD
    chia *= _ASEC2RAD

    sa = math.sin(eps0)
    ca = math.cos(eps0)
    sb = math.sin(-psia)
    cb = math.cos(-psia)
    sc = math.sin(-omegaa)
    cc = math.cos(-omegaa)
    sd = math.sin(chia)
    cd = math.cos(chia)

    xx =  cd * cb - sb * sd * cc
    yx =  cd * sb * ca + sd * cc * cb * ca - sa * sd * sc
    zx =  cd * sb * sa + sd * cc * cb * sa + ca * sd * sc
    xy = -sd * cb - sb * cd * cc
    yy = -sd * sb * ca + cd * cc * cb * ca - sa * cd * sc
    zy = -sd * sb * sa + cd * cc * cb * sa + ca * cd * sc
    xz =  sb * sc
    yz = -sc * cb * ca - sa * cc
    zz = -sc * cb * sa + cc * ca
    if direction == _PrecessDir.Into2000:
        # Perform rotation from other epoch to J2000.0.
        return RotationMatrix([
            [xx, yx, zx],
            [xy, yy, zy],
            [xz, yz, zz]
        ])

    if direction == _PrecessDir.From2000:
        # Perform rotation from J2000.0 to other epoch.
        return RotationMatrix([
            [xx, xy, xz],
            [yx, yy, yz],
            [zx, zy, zz]
        ])

    raise Error('Inalid precession direction')

def _rotate(rot: RotationMatrix, vec: List[float]) -> List[float]:
    return [
        rot.rot[0][0]*vec[0] + rot.rot[1][0]*vec[1] + rot.rot[2][0]*vec[2],
        rot.rot[0][1]*vec[0] + rot.rot[1][1]*vec[1] + rot.rot[2][1]*vec[2],
        rot.rot[0][2]*vec[0] + rot.rot[1][2]*vec[1] + rot.rot[2][2]*vec[2]
    ]

def _precession(pos: List[float], time: Time, direction: _PrecessDir) -> List[float]:
    r = _precession_rot(time, direction)
    return _rotate(r, pos)


class _TerseVector:
    '''A 3D vector that is not attached to a time. Used privately inside this module for conciseness.'''

    def __init__(self, x: float, y: float, z: float) -> None:
        self.x = x
        self.y = y
        self.z = z

    def clone(self) -> "_TerseVector":
        '''Create a copy of this vector.'''
        return _TerseVector(self.x, self.y, self.z)

    @staticmethod
    def zero() -> "_TerseVector":
        '''Return a zero vector.'''
        return _TerseVector(0.0, 0.0, 0.0)

    def ToAstroVector(self, time: Time) -> "Vector":
        '''Convert _TerseVector object to Vector object.'''
        return Vector(self.x, self.y, self.z, time)

    def quadrature(self) -> float:
        '''Return magnitude squared of this vector.'''
        return self.x**2 + self.y**2 + self.z**2

    def mean(self, other: "_TerseVector") -> "_TerseVector":
        '''Return the average of this vector and another vector.'''
        return _TerseVector((self.x + other.x)/2.0, (self.y + other.y)/2.0, (self.z + other.z)/2.0)

    def __add__(self, other: "_TerseVector") -> "_TerseVector":
        return _TerseVector(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: "_TerseVector") -> "_TerseVector":
        return _TerseVector(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, scalar: float) -> "_TerseVector":
        return _TerseVector(scalar * self.x, scalar * self.y, scalar * self.z)

    def __rmul__(self, scalar: float) -> "_TerseVector":
        return _TerseVector(scalar * self.x, scalar * self.y, scalar * self.z)

    def __truediv__(self, scalar: float) -> "_TerseVector":
        return _TerseVector(self.x / scalar, self.y / scalar, self.z / scalar)



class Equatorial:
    """Equatorial angular coordinates

    Coordinates of a celestial body as seen from the Earth.
    Can be geocentric or topocentric, depending on context.
    The coordinates are oriented with respect to the Earth's
    equator projected onto the sky.

    Attributes
    ----------
    ra : float
        Right ascension in sidereal hours.
    dec : float
        Declination in degrees.
    dist : float
        Distance to the celestial body in AU.
    vec : Vector
        The equatorial coordinates in cartesian form, using AU distance units.
        x = direction of the March equinox,
        y = direction of the June solstice,
        z = north.
    """
    def __init__(self, ra: float, dec: float, dist: float, vec: Vector) -> None:
        self.ra = ra
        self.dec = dec
        self.dist = dist
        self.vec = vec

    def __repr__(self) -> str:
        return 'Equatorial(ra={}, dec={}, dist={}, vec={})'.format(self.ra, self.dec, self.dist, repr(self.vec))


def _vector2radec(pos: List[float], time: Time) -> Equatorial:
    xyproj = pos[0]*pos[0] + pos[1]*pos[1]
    dist = math.sqrt(xyproj + pos[2]*pos[2])
    if xyproj == 0.0:
        if pos[2] == 0.0:
            # Indeterminate coordinates: pos vector has zero length.
            raise BadVectorError()
        ra = 0.0
        if pos[2] < 0.0:
            dec = -90.0
        else:
            dec = +90.0
    else:
        ra = _RAD2HOUR * math.atan2(pos[1], pos[0])
        if ra < 0:
            ra += 24
        dec = math.degrees(math.atan2(pos[2], math.sqrt(xyproj)))
    vec = Vector(pos[0], pos[1], pos[2], time)
    return Equatorial(ra, dec, dist, vec)


def _nutation_rot(time: Time, direction: _PrecessDir) -> RotationMatrix:
    tilt = time._etilt()
    oblm = math.radians(tilt.mobl)
    oblt = math.radians(tilt.tobl)
    psi = tilt.dpsi * _ASEC2RAD
    cobm = math.cos(oblm)
    sobm = math.sin(oblm)
    cobt = math.cos(oblt)
    sobt = math.sin(oblt)
    cpsi = math.cos(psi)
    spsi = math.sin(psi)

    xx = cpsi
    yx = -spsi * cobm
    zx = -spsi * sobm
    xy = spsi * cobt
    yy = cpsi * cobm * cobt + sobm * sobt
    zy = cpsi * sobm * cobt - cobm * sobt
    xz = spsi * sobt
    yz = cpsi * cobm * sobt - sobm * cobt
    zz = cpsi * sobm * sobt + cobm * cobt

    if direction == _PrecessDir.From2000:
        # convert J2000 to of-date
        return RotationMatrix([
            [xx, xy, xz],
            [yx, yy, yz],
            [zx, zy, zz]
        ])

    if direction == _PrecessDir.Into2000:
        # convert of-date to J2000
        return RotationMatrix([
            [xx, yx, zx],
            [xy, yy, zy],
            [xz, yz, zz]
        ])

    raise Error('Invalid nutation direction')

def _nutation(pos: List[float], time: Time, direction: _PrecessDir) -> List[float]:
    r = _nutation_rot(time, direction)
    return _rotate(r, pos)

def _era(time: Time) -> float:        # Earth Rotation Angle
    thet1 = 0.7790572732640 + 0.00273781191135448 * time.ut
    thet3 = math.fmod(time.ut, 1.0)
    theta = 360.0 * math.fmod((thet1 + thet3), 1.0)
    if theta < 0.0:
        theta += 360.0
    return theta

def SiderealTime(time: Time) -> float:
    """Calculates Greenwich Apparent Sidereal Time (GAST).

    Given a date and time, this function calculates the rotation of the
    Earth, represented by the equatorial angle of the Greenwich prime meridian
    with respect to distant stars (not the Sun, which moves relative to background
    stars by almost one degree per day).
    This angle is called Greenwich Apparent Sidereal Time (GAST).
    GAST is measured in sidereal hours in the half-open range [0, 24).
    When GAST = 0, it means the prime meridian is aligned with the of-date equinox,
    corrected at that time for precession and nutation of the Earth's axis.
    In this context, the "equinox" is the direction in space where the Earth's
    orbital plane (the ecliptic) intersects with the plane of the Earth's equator,
    at the location on the Earth's orbit of the (seasonal) March equinox.
    As the Earth rotates, GAST increases from 0 up to 24 sidereal hours,
    then starts over at 0.
    To convert to degrees, multiply the return value by 15.

    Parameters
    ----------
    time : Time
        The date and time for which to find GAST.
        As an optimization, this function caches the sidereal time value in `time`,
        unless it has already been cached, in which case the cached value is reused.

    Returns
    -------
    float
        GAST expressed in sidereal hours.
    """
    if time._st is None:
        t = time.tt / 36525.0
        eqeq = 15.0 * time._etilt().ee    # Replace with eqeq=0 to get GMST instead of GAST (if we ever need it)
        theta = _era(time)
        st = (eqeq + 0.014506 +
            (((( -    0.0000000368   * t
                -    0.000029956  ) * t
                -    0.00000044   ) * t
                +    1.3915817    ) * t
                + 4612.156534     ) * t)
        gst = math.fmod((st/3600.0 + theta), 360.0) / 15.0
        if gst < 0.0:
            gst += 24.0
        time._st = gst
    # return sidereal hours in the half-open range [0, 24).
    return time._st

def _terra_posvel(observer: Observer, st: float) -> List[float]:
    phi = math.radians(observer.latitude)
    sinphi = math.sin(phi)
    cosphi = math.cos(phi)
    c = 1.0 / math.hypot(cosphi, sinphi*_EARTH_FLATTENING)
    s = _EARTH_FLATTENING_SQUARED * c
    ht_km = observer.height / 1000.0
    ach = _EARTH_EQUATORIAL_RADIUS_KM*c + ht_km
    ash = _EARTH_EQUATORIAL_RADIUS_KM*s + ht_km
    stlocl = math.radians(15.0*st + observer.longitude)
    sinst = math.sin(stlocl)
    cosst = math.cos(stlocl)
    return [
        ach * cosphi * cosst / KM_PER_AU,
        ach * cosphi * sinst / KM_PER_AU,
        ash * sinphi / KM_PER_AU,
        -_ANGVEL * ach * cosphi * sinst * 86400 / KM_PER_AU,
        +_ANGVEL * ach * cosphi * cosst * 86400 / KM_PER_AU,
        0.0
    ]

def _terra(observer: Observer, st: float) -> List[float]:
    return _terra_posvel(observer, st)[0:3]

def _geo_pos(time: Time, observer: Observer) -> List[float]:
    gast = SiderealTime(time)
    pos1 = _terra(observer, gast)
    pos2 = _nutation(pos1, time, _PrecessDir.Into2000)
    outpos = _precession(pos2, time, _PrecessDir.Into2000)
    return outpos

def _spin(angle: float, pos1: List[float]) -> List[float]:
    angr = math.radians(angle)
    cosang = math.cos(angr)
    sinang = math.sin(angr)
    return [
        +cosang*pos1[0] + sinang*pos1[1],
        -sinang*pos1[0] + cosang*pos1[1],
        pos1[2]
    ]

#----------------------------------------------------------------------------
# BEGIN CalcMoon

def _Array1(xmin: int, xmax: int) -> Dict[int, complex]:
    return dict((key, 0j) for key in range(xmin, 1+xmax))

def _Array2(xmin: int, xmax: int, ymin: int, ymax: int) -> Dict[int, Dict[int, complex]]:
    return dict((key, _Array1(ymin, ymax)) for key in range(xmin, 1+xmax))

class _moonpos:
    def __init__(self, lon: float, lat: float, dist: float) -> None:
        self.geo_eclip_lon = lon
        self.geo_eclip_lat = lat
        self.distance_au = dist

def _CalcMoon(time: Time) -> _moonpos:
    T = time.tt / 36525
    ex = _Array2(-6, 6, 1, 4)

    def Sine(phi: float) -> float:
        return math.sin(_PI2 * phi)

    def Frac(x: float) -> float:
        return x - math.floor(x)

    T2 = T*T
    DLAM = 0.0
    DS = 0.0
    GAM1C = 0.0
    SINPI = 3422.7000
    S1 = Sine(0.19833+0.05611*T)
    S2 = Sine(0.27869+0.04508*T)
    S3 = Sine(0.16827-0.36903*T)
    S4 = Sine(0.34734-5.37261*T)
    S5 = Sine(0.10498-5.37899*T)
    S6 = Sine(0.42681-0.41855*T)
    S7 = Sine(0.14943-5.37511*T)
    DL0 = 0.84*S1+0.31*S2+14.27*S3+ 7.26*S4+ 0.28*S5+0.24*S6
    DL  = 2.94*S1+0.31*S2+14.27*S3+ 9.34*S4+ 1.12*S5+0.83*S6
    DLS =-6.40*S1                                   -1.89*S6
    DF  = 0.21*S1+0.31*S2+14.27*S3-88.70*S4-15.30*S5+0.24*S6-1.86*S7
    DD  = DL0-DLS
    DGAM  = ((-3332E-9 * Sine(0.59734-5.37261*T)
               -539E-9 * Sine(0.35498-5.37899*T)
                -64E-9 * Sine(0.39943-5.37511*T)))

    L0 = _PI2*Frac(0.60643382+1336.85522467*T-0.00000313*T2) + DL0/_ARC
    L  = _PI2*Frac(0.37489701+1325.55240982*T+0.00002565*T2) + DL /_ARC
    LS = _PI2*Frac(0.99312619+  99.99735956*T-0.00000044*T2) + DLS/_ARC
    F  = _PI2*Frac(0.25909118+1342.22782980*T-0.00000892*T2) + DF /_ARC
    D  = _PI2*Frac(0.82736186+1236.85308708*T-0.00000397*T2) + DD /_ARC

    I = 1
    while I <= 4:
        if I == 1:
            ARG=L; MAX=4; FAC=1.000002208
        elif I == 2:
            ARG=LS; MAX=3; FAC=0.997504612-0.002495388*T
        elif I == 3:
            ARG=F; MAX=4; FAC=1.000002708+139.978*DGAM
        else:
            ARG=D; MAX=6; FAC=1.0

        ex[0][I] = complex(1, 0)
        ex[1][I] = complex(FAC * math.cos(ARG), FAC * math.sin(ARG))

        J = 2
        while J <= MAX:
            ex[J][I] = ex[J-1][I] * ex[1][I]
            J += 1

        J = 1
        while J <= MAX:
            ex[-J][I] = ex[J][I].conjugate()
            J += 1

        I += 1



    # AddSol(13.902000, 14.060000, -0.001000, 0.260700, 0.000000, 0.000000, 0.000000, 4.000000)
    z = ex[4][4]
    DLAM  += 13.902 * z.imag
    DS    += 14.06 * z.imag
    GAM1C += -0.001 * z.real
    SINPI += 0.2607 * z.real

    # AddSol(0.403000, -4.010000, 0.394000, 0.002300, 0.000000, 0.000000, 0.000000, 3.000000)
    z = ex[3][4]
    DLAM  += 0.403 * z.imag
    DS    += -4.01 * z.imag
    GAM1C += 0.394 * z.real
    SINPI += 0.0023 * z.real

    # AddSol(2369.912000, 2373.360000, 0.601000, 28.233300, 0.000000, 0.000000, 0.000000, 2.000000)
    z = ex[2][4]
    DLAM  += 2369.912 * z.imag
    DS    += 2373.36 * z.imag
    GAM1C += 0.601 * z.real
    SINPI += 28.2333 * z.real

    # AddSol(-125.154000, -112.790000, -0.725000, -0.978100, 0.000000, 0.000000, 0.000000, 1.000000)
    z = ex[1][4]
    DLAM  += -125.154 * z.imag
    DS    += -112.79 * z.imag
    GAM1C += -0.725 * z.real
    SINPI += -0.9781 * z.real

    # AddSol(1.979000, 6.980000, -0.445000, 0.043300, 1.000000, 0.000000, 0.000000, 4.000000)
    z = ex[1][1] * ex[4][4]
    DLAM  += 1.979 * z.imag
    DS    += 6.98 * z.imag
    GAM1C += -0.445 * z.real
    SINPI += 0.0433 * z.real

    # AddSol(191.953000, 192.720000, 0.029000, 3.086100, 1.000000, 0.000000, 0.000000, 2.000000)
    z = ex[1][1] * ex[2][4]
    DLAM  += 191.953 * z.imag
    DS    += 192.72 * z.imag
    GAM1C += 0.029 * z.real
    SINPI += 3.0861 * z.real

    # AddSol(-8.466000, -13.510000, 0.455000, -0.109300, 1.000000, 0.000000, 0.000000, 1.000000)
    z = ex[1][1] * ex[1][4]
    DLAM  += -8.466 * z.imag
    DS    += -13.51 * z.imag
    GAM1C += 0.455 * z.real
    SINPI += -0.1093 * z.real

    # AddSol(22639.500000, 22609.070000, 0.079000, 186.539800, 1.000000, 0.000000, 0.000000, 0.000000)
    z = ex[1][1]
    DLAM  += 22639.500 * z.imag
    DS    += 22609.07 * z.imag
    GAM1C += 0.079 * z.real
    SINPI += 186.5398 * z.real

    # AddSol(18.609000, 3.590000, -0.094000, 0.011800, 1.000000, 0.000000, 0.000000, -1.000000)
    z = ex[1][1] * ex[-1][4]
    DLAM  += 18.609 * z.imag
    DS    += 3.59 * z.imag
    GAM1C += -0.094 * z.real
    SINPI += 0.0118 * z.real

    # AddSol(-4586.465000, -4578.130000, -0.077000, 34.311700, 1.000000, 0.000000, 0.000000, -2.000000)
    z = ex[1][1] * ex[-2][4]
    DLAM  += -4586.465 * z.imag
    DS    += -4578.13 * z.imag
    GAM1C += -0.077 * z.real
    SINPI += 34.3117 * z.real

    # AddSol(3.215000, 5.440000, 0.192000, -0.038600, 1.000000, 0.000000, 0.000000, -3.000000)
    z = ex[1][1] * ex[-3][4]
    DLAM  += 3.215 * z.imag
    DS    += 5.44 * z.imag
    GAM1C += 0.192 * z.real
    SINPI += -0.0386 * z.real

    # AddSol(-38.428000, -38.640000, 0.001000, 0.600800, 1.000000, 0.000000, 0.000000, -4.000000)
    z = ex[1][1] * ex[-4][4]
    DLAM  += -38.428 * z.imag
    DS    += -38.64 * z.imag
    GAM1C += 0.001 * z.real
    SINPI += 0.6008 * z.real

    # AddSol(-0.393000, -1.430000, -0.092000, 0.008600, 1.000000, 0.000000, 0.000000, -6.000000)
    z = ex[1][1] * ex[-6][4]
    DLAM  += -0.393 * z.imag
    DS    += -1.43 * z.imag
    GAM1C += -0.092 * z.real
    SINPI += 0.0086 * z.real

    # AddSol(-0.289000, -1.590000, 0.123000, -0.005300, 0.000000, 1.000000, 0.000000, 4.000000)
    z = ex[1][2] * ex[4][4]
    DLAM  += -0.289 * z.imag
    DS    += -1.59 * z.imag
    GAM1C += 0.123 * z.real
    SINPI += -0.0053 * z.real

    # AddSol(-24.420000, -25.100000, 0.040000, -0.300000, 0.000000, 1.000000, 0.000000, 2.000000)
    z = ex[1][2] * ex[2][4]
    DLAM  += -24.420 * z.imag
    DS    += -25.10 * z.imag
    GAM1C += 0.040 * z.real
    SINPI += -0.3000 * z.real

    # AddSol(18.023000, 17.930000, 0.007000, 0.149400, 0.000000, 1.000000, 0.000000, 1.000000)
    z = ex[1][2] * ex[1][4]
    DLAM  += 18.023 * z.imag
    DS    += 17.93 * z.imag
    GAM1C += 0.007 * z.real
    SINPI += 0.1494 * z.real

    # AddSol(-668.146000, -126.980000, -1.302000, -0.399700, 0.000000, 1.000000, 0.000000, 0.000000)
    z = ex[1][2]
    DLAM  += -668.146 * z.imag
    DS    += -126.98 * z.imag
    GAM1C += -1.302 * z.real
    SINPI += -0.3997 * z.real

    # AddSol(0.560000, 0.320000, -0.001000, -0.003700, 0.000000, 1.000000, 0.000000, -1.000000)
    z = ex[1][2] * ex[-1][4]
    DLAM  += 0.560 * z.imag
    DS    += 0.32 * z.imag
    GAM1C += -0.001 * z.real
    SINPI += -0.0037 * z.real

    # AddSol(-165.145000, -165.060000, 0.054000, 1.917800, 0.000000, 1.000000, 0.000000, -2.000000)
    z = ex[1][2] * ex[-2][4]
    DLAM  += -165.145 * z.imag
    DS    += -165.06 * z.imag
    GAM1C += 0.054 * z.real
    SINPI += 1.9178 * z.real

    # AddSol(-1.877000, -6.460000, -0.416000, 0.033900, 0.000000, 1.000000, 0.000000, -4.000000)
    z = ex[1][2] * ex[-4][4]
    DLAM  += -1.877 * z.imag
    DS    += -6.46 * z.imag
    GAM1C += -0.416 * z.real
    SINPI += 0.0339 * z.real

    # AddSol(0.213000, 1.020000, -0.074000, 0.005400, 2.000000, 0.000000, 0.000000, 4.000000)
    z = ex[2][1] * ex[4][4]
    DLAM  += 0.213 * z.imag
    DS    += 1.02 * z.imag
    GAM1C += -0.074 * z.real
    SINPI += 0.0054 * z.real

    # AddSol(14.387000, 14.780000, -0.017000, 0.283300, 2.000000, 0.000000, 0.000000, 2.000000)
    z = ex[2][1] * ex[2][4]
    DLAM  += 14.387 * z.imag
    DS    += 14.78 * z.imag
    GAM1C += -0.017 * z.real
    SINPI += 0.2833 * z.real

    # AddSol(-0.586000, -1.200000, 0.054000, -0.010000, 2.000000, 0.000000, 0.000000, 1.000000)
    z = ex[2][1] * ex[1][4]
    DLAM  += -0.586 * z.imag
    DS    += -1.20 * z.imag
    GAM1C += 0.054 * z.real
    SINPI += -0.0100 * z.real

    # AddSol(769.016000, 767.960000, 0.107000, 10.165700, 2.000000, 0.000000, 0.000000, 0.000000)
    z = ex[2][1]
    DLAM  += 769.016 * z.imag
    DS    += 767.96 * z.imag
    GAM1C += 0.107 * z.real
    SINPI += 10.1657 * z.real

    # AddSol(1.750000, 2.010000, -0.018000, 0.015500, 2.000000, 0.000000, 0.000000, -1.000000)
    z = ex[2][1] * ex[-1][4]
    DLAM  += 1.750 * z.imag
    DS    += 2.01 * z.imag
    GAM1C += -0.018 * z.real
    SINPI += 0.0155 * z.real

    # AddSol(-211.656000, -152.530000, 5.679000, -0.303900, 2.000000, 0.000000, 0.000000, -2.000000)
    z = ex[2][1] * ex[-2][4]
    DLAM  += -211.656 * z.imag
    DS    += -152.53 * z.imag
    GAM1C += 5.679 * z.real
    SINPI += -0.3039 * z.real

    # AddSol(1.225000, 0.910000, -0.030000, -0.008800, 2.000000, 0.000000, 0.000000, -3.000000)
    z = ex[2][1] * ex[-3][4]
    DLAM  += 1.225 * z.imag
    DS    += 0.91 * z.imag
    GAM1C += -0.030 * z.real
    SINPI += -0.0088 * z.real

    # AddSol(-30.773000, -34.070000, -0.308000, 0.372200, 2.000000, 0.000000, 0.000000, -4.000000)
    z = ex[2][1] * ex[-4][4]
    DLAM  += -30.773 * z.imag
    DS    += -34.07 * z.imag
    GAM1C += -0.308 * z.real
    SINPI += 0.3722 * z.real

    # AddSol(-0.570000, -1.400000, -0.074000, 0.010900, 2.000000, 0.000000, 0.000000, -6.000000)
    z = ex[2][1] * ex[-6][4]
    DLAM  += -0.570 * z.imag
    DS    += -1.40 * z.imag
    GAM1C += -0.074 * z.real
    SINPI += 0.0109 * z.real

    # AddSol(-2.921000, -11.750000, 0.787000, -0.048400, 1.000000, 1.000000, 0.000000, 2.000000)
    z = ex[1][1] * ex[1][2] * ex[2][4]
    DLAM  += -2.921 * z.imag
    DS    += -11.75 * z.imag
    GAM1C += 0.787 * z.real
    SINPI += -0.0484 * z.real

    # AddSol(1.267000, 1.520000, -0.022000, 0.016400, 1.000000, 1.000000, 0.000000, 1.000000)
    z = ex[1][1] * ex[1][2] * ex[1][4]
    DLAM  += 1.267 * z.imag
    DS    += 1.52 * z.imag
    GAM1C += -0.022 * z.real
    SINPI += 0.0164 * z.real

    # AddSol(-109.673000, -115.180000, 0.461000, -0.949000, 1.000000, 1.000000, 0.000000, 0.000000)
    z = ex[1][1] * ex[1][2]
    DLAM  += -109.673 * z.imag
    DS    += -115.18 * z.imag
    GAM1C += 0.461 * z.real
    SINPI += -0.9490 * z.real

    # AddSol(-205.962000, -182.360000, 2.056000, 1.443700, 1.000000, 1.000000, 0.000000, -2.000000)
    z = ex[1][1] * ex[1][2] * ex[-2][4]
    DLAM  += -205.962 * z.imag
    DS    += -182.36 * z.imag
    GAM1C += 2.056 * z.real
    SINPI += 1.4437 * z.real

    # AddSol(0.233000, 0.360000, 0.012000, -0.002500, 1.000000, 1.000000, 0.000000, -3.000000)
    z = ex[1][1] * ex[1][2] * ex[-3][4]
    DLAM  += 0.233 * z.imag
    DS    += 0.36 * z.imag
    GAM1C += 0.012 * z.real
    SINPI += -0.0025 * z.real

    # AddSol(-4.391000, -9.660000, -0.471000, 0.067300, 1.000000, 1.000000, 0.000000, -4.000000)
    z = ex[1][1] * ex[1][2] * ex[-4][4]
    DLAM  += -4.391 * z.imag
    DS    += -9.66 * z.imag
    GAM1C += -0.471 * z.real
    SINPI += 0.0673 * z.real

    # AddSol(0.283000, 1.530000, -0.111000, 0.006000, 1.000000, -1.000000, 0.000000, 4.000000)
    z = ex[1][1] * ex[-1][2] * ex[4][4]
    DLAM  += 0.283 * z.imag
    DS    += 1.53 * z.imag
    GAM1C += -0.111 * z.real
    SINPI += 0.0060 * z.real

    # AddSol(14.577000, 31.700000, -1.540000, 0.230200, 1.000000, -1.000000, 0.000000, 2.000000)
    z = ex[1][1] * ex[-1][2] * ex[2][4]
    DLAM  += 14.577 * z.imag
    DS    += 31.70 * z.imag
    GAM1C += -1.540 * z.real
    SINPI += 0.2302 * z.real

    # AddSol(147.687000, 138.760000, 0.679000, 1.152800, 1.000000, -1.000000, 0.000000, 0.000000)
    z = ex[1][1] * ex[-1][2]
    DLAM  += 147.687 * z.imag
    DS    += 138.76 * z.imag
    GAM1C += 0.679 * z.real
    SINPI += 1.1528 * z.real

    # AddSol(-1.089000, 0.550000, 0.021000, 0.000000, 1.000000, -1.000000, 0.000000, -1.000000)
    z = ex[1][1] * ex[-1][2] * ex[-1][4]
    DLAM  += -1.089 * z.imag
    DS    += 0.55 * z.imag
    GAM1C += 0.021 * z.real

    # AddSol(28.475000, 23.590000, -0.443000, -0.225700, 1.000000, -1.000000, 0.000000, -2.000000)
    z = ex[1][1] * ex[-1][2] * ex[-2][4]
    DLAM  += 28.475 * z.imag
    DS    += 23.59 * z.imag
    GAM1C += -0.443 * z.real
    SINPI += -0.2257 * z.real

    # AddSol(-0.276000, -0.380000, -0.006000, -0.003600, 1.000000, -1.000000, 0.000000, -3.000000)
    z = ex[1][1] * ex[-1][2] * ex[-3][4]
    DLAM  += -0.276 * z.imag
    DS    += -0.38 * z.imag
    GAM1C += -0.006 * z.real
    SINPI += -0.0036 * z.real

    # AddSol(0.636000, 2.270000, 0.146000, -0.010200, 1.000000, -1.000000, 0.000000, -4.000000)
    z = ex[1][1] * ex[-1][2] * ex[-4][4]
    DLAM  += 0.636 * z.imag
    DS    += 2.27 * z.imag
    GAM1C += 0.146 * z.real
    SINPI += -0.0102 * z.real

    # AddSol(-0.189000, -1.680000, 0.131000, -0.002800, 0.000000, 2.000000, 0.000000, 2.000000)
    z = ex[2][2] * ex[2][4]
    DLAM  += -0.189 * z.imag
    DS    += -1.68 * z.imag
    GAM1C += 0.131 * z.real
    SINPI += -0.0028 * z.real

    # AddSol(-7.486000, -0.660000, -0.037000, -0.008600, 0.000000, 2.000000, 0.000000, 0.000000)
    z = ex[2][2]
    DLAM  += -7.486 * z.imag
    DS    += -0.66 * z.imag
    GAM1C += -0.037 * z.real
    SINPI += -0.0086 * z.real

    # AddSol(-8.096000, -16.350000, -0.740000, 0.091800, 0.000000, 2.000000, 0.000000, -2.000000)
    z = ex[2][2] * ex[-2][4]
    DLAM  += -8.096 * z.imag
    DS    += -16.35 * z.imag
    GAM1C += -0.740 * z.real
    SINPI += 0.0918 * z.real

    # AddSol(-5.741000, -0.040000, 0.000000, -0.000900, 0.000000, 0.000000, 2.000000, 2.000000)
    z = ex[2][3] * ex[2][4]
    DLAM  += -5.741 * z.imag
    DS    += -0.04 * z.imag
    SINPI += -0.0009 * z.real

    # AddSol(0.255000, 0.000000, 0.000000, 0.000000, 0.000000, 0.000000, 2.000000, 1.000000)
    z = ex[2][3] * ex[1][4]
    DLAM  += 0.255 * z.imag

    # AddSol(-411.608000, -0.200000, 0.000000, -0.012400, 0.000000, 0.000000, 2.000000, 0.000000)
    z = ex[2][3]
    DLAM  += -411.608 * z.imag
    DS    += -0.20 * z.imag
    SINPI += -0.0124 * z.real

    # AddSol(0.584000, 0.840000, 0.000000, 0.007100, 0.000000, 0.000000, 2.000000, -1.000000)
    z = ex[2][3] * ex[-1][4]
    DLAM  += 0.584 * z.imag
    DS    += 0.84 * z.imag
    SINPI += 0.0071 * z.real

    # AddSol(-55.173000, -52.140000, 0.000000, -0.105200, 0.000000, 0.000000, 2.000000, -2.000000)
    z = ex[2][3] * ex[-2][4]
    DLAM  += -55.173 * z.imag
    DS    += -52.14 * z.imag
    SINPI += -0.1052 * z.real

    # AddSol(0.254000, 0.250000, 0.000000, -0.001700, 0.000000, 0.000000, 2.000000, -3.000000)
    z = ex[2][3] * ex[-3][4]
    DLAM  += 0.254 * z.imag
    DS    += 0.25 * z.imag
    SINPI += -0.0017 * z.real

    # AddSol(0.025000, -1.670000, 0.000000, 0.003100, 0.000000, 0.000000, 2.000000, -4.000000)
    z = ex[2][3] * ex[-4][4]
    DLAM  += 0.025 * z.imag
    DS    += -1.67 * z.imag
    SINPI += 0.0031 * z.real

    # AddSol(1.060000, 2.960000, -0.166000, 0.024300, 3.000000, 0.000000, 0.000000, 2.000000)
    z = ex[3][1] * ex[2][4]
    DLAM  += 1.060 * z.imag
    DS    += 2.96 * z.imag
    GAM1C += -0.166 * z.real
    SINPI += 0.0243 * z.real

    # AddSol(36.124000, 50.640000, -1.300000, 0.621500, 3.000000, 0.000000, 0.000000, 0.000000)
    z = ex[3][1]
    DLAM  += 36.124 * z.imag
    DS    += 50.64 * z.imag
    GAM1C += -1.300 * z.real
    SINPI += 0.6215 * z.real

    # AddSol(-13.193000, -16.400000, 0.258000, -0.118700, 3.000000, 0.000000, 0.000000, -2.000000)
    z = ex[3][1] * ex[-2][4]
    DLAM  += -13.193 * z.imag
    DS    += -16.40 * z.imag
    GAM1C += 0.258 * z.real
    SINPI += -0.1187 * z.real

    # AddSol(-1.187000, -0.740000, 0.042000, 0.007400, 3.000000, 0.000000, 0.000000, -4.000000)
    z = ex[3][1] * ex[-4][4]
    DLAM  += -1.187 * z.imag
    DS    += -0.74 * z.imag
    GAM1C += 0.042 * z.real
    SINPI += 0.0074 * z.real

    # AddSol(-0.293000, -0.310000, -0.002000, 0.004600, 3.000000, 0.000000, 0.000000, -6.000000)
    z = ex[3][1] * ex[-6][4]
    DLAM  += -0.293 * z.imag
    DS    += -0.31 * z.imag
    GAM1C += -0.002 * z.real
    SINPI += 0.0046 * z.real

    # AddSol(-0.290000, -1.450000, 0.116000, -0.005100, 2.000000, 1.000000, 0.000000, 2.000000)
    z = ex[2][1] * ex[1][2] * ex[2][4]
    DLAM  += -0.290 * z.imag
    DS    += -1.45 * z.imag
    GAM1C += 0.116 * z.real
    SINPI += -0.0051 * z.real

    # AddSol(-7.649000, -10.560000, 0.259000, -0.103800, 2.000000, 1.000000, 0.000000, 0.000000)
    z = ex[2][1] * ex[1][2]
    DLAM  += -7.649 * z.imag
    DS    += -10.56 * z.imag
    GAM1C += 0.259 * z.real
    SINPI += -0.1038 * z.real

    # AddSol(-8.627000, -7.590000, 0.078000, -0.019200, 2.000000, 1.000000, 0.000000, -2.000000)
    z = ex[2][1] * ex[1][2] * ex[-2][4]
    DLAM  += -8.627 * z.imag
    DS    += -7.59 * z.imag
    GAM1C += 0.078 * z.real
    SINPI += -0.0192 * z.real

    # AddSol(-2.740000, -2.540000, 0.022000, 0.032400, 2.000000, 1.000000, 0.000000, -4.000000)
    z = ex[2][1] * ex[1][2] * ex[-4][4]
    DLAM  += -2.740 * z.imag
    DS    += -2.54 * z.imag
    GAM1C += 0.022 * z.real
    SINPI += 0.0324 * z.real

    # AddSol(1.181000, 3.320000, -0.212000, 0.021300, 2.000000, -1.000000, 0.000000, 2.000000)
    z = ex[2][1] * ex[-1][2] * ex[2][4]
    DLAM  += 1.181 * z.imag
    DS    += 3.32 * z.imag
    GAM1C += -0.212 * z.real
    SINPI += 0.0213 * z.real

    # AddSol(9.703000, 11.670000, -0.151000, 0.126800, 2.000000, -1.000000, 0.000000, 0.000000)
    z = ex[2][1] * ex[-1][2]
    DLAM  += 9.703 * z.imag
    DS    += 11.67 * z.imag
    GAM1C += -0.151 * z.real
    SINPI += 0.1268 * z.real

    # AddSol(-0.352000, -0.370000, 0.001000, -0.002800, 2.000000, -1.000000, 0.000000, -1.000000)
    z = ex[2][1] * ex[-1][2] * ex[-1][4]
    DLAM  += -0.352 * z.imag
    DS    += -0.37 * z.imag
    GAM1C += 0.001 * z.real
    SINPI += -0.0028 * z.real

    # AddSol(-2.494000, -1.170000, -0.003000, -0.001700, 2.000000, -1.000000, 0.000000, -2.000000)
    z = ex[2][1] * ex[-1][2] * ex[-2][4]
    DLAM  += -2.494 * z.imag
    DS    += -1.17 * z.imag
    GAM1C += -0.003 * z.real
    SINPI += -0.0017 * z.real

    # AddSol(0.360000, 0.200000, -0.012000, -0.004300, 2.000000, -1.000000, 0.000000, -4.000000)
    z = ex[2][1] * ex[-1][2] * ex[-4][4]
    DLAM  += 0.360 * z.imag
    DS    += 0.20 * z.imag
    GAM1C += -0.012 * z.real
    SINPI += -0.0043 * z.real

    # AddSol(-1.167000, -1.250000, 0.008000, -0.010600, 1.000000, 2.000000, 0.000000, 0.000000)
    z = ex[1][1] * ex[2][2]
    DLAM  += -1.167 * z.imag
    DS    += -1.25 * z.imag
    GAM1C += 0.008 * z.real
    SINPI += -0.0106 * z.real

    # AddSol(-7.412000, -6.120000, 0.117000, 0.048400, 1.000000, 2.000000, 0.000000, -2.000000)
    z = ex[1][1] * ex[2][2] * ex[-2][4]
    DLAM  += -7.412 * z.imag
    DS    += -6.12 * z.imag
    GAM1C += 0.117 * z.real
    SINPI += 0.0484 * z.real

    # AddSol(-0.311000, -0.650000, -0.032000, 0.004400, 1.000000, 2.000000, 0.000000, -4.000000)
    z = ex[1][1] * ex[2][2] * ex[-4][4]
    DLAM  += -0.311 * z.imag
    DS    += -0.65 * z.imag
    GAM1C += -0.032 * z.real
    SINPI += 0.0044 * z.real

    # AddSol(0.757000, 1.820000, -0.105000, 0.011200, 1.000000, -2.000000, 0.000000, 2.000000)
    z = ex[1][1] * ex[-2][2] * ex[2][4]
    DLAM  += 0.757 * z.imag
    DS    += 1.82 * z.imag
    GAM1C += -0.105 * z.real
    SINPI += 0.0112 * z.real

    # AddSol(2.580000, 2.320000, 0.027000, 0.019600, 1.000000, -2.000000, 0.000000, 0.000000)
    z = ex[1][1] * ex[-2][2]
    DLAM  += 2.580 * z.imag
    DS    += 2.32 * z.imag
    GAM1C += 0.027 * z.real
    SINPI += 0.0196 * z.real

    # AddSol(2.533000, 2.400000, -0.014000, -0.021200, 1.000000, -2.000000, 0.000000, -2.000000)
    z = ex[1][1] * ex[-2][2] * ex[-2][4]
    DLAM  += 2.533 * z.imag
    DS    += 2.40 * z.imag
    GAM1C += -0.014 * z.real
    SINPI += -0.0212 * z.real

    # AddSol(-0.344000, -0.570000, -0.025000, 0.003600, 0.000000, 3.000000, 0.000000, -2.000000)
    z = ex[3][2] * ex[-2][4]
    DLAM  += -0.344 * z.imag
    DS    += -0.57 * z.imag
    GAM1C += -0.025 * z.real
    SINPI += 0.0036 * z.real

    # AddSol(-0.992000, -0.020000, 0.000000, 0.000000, 1.000000, 0.000000, 2.000000, 2.000000)
    z = ex[1][1] * ex[2][3] * ex[2][4]
    DLAM  += -0.992 * z.imag
    DS    += -0.02 * z.imag

    # AddSol(-45.099000, -0.020000, 0.000000, -0.001000, 1.000000, 0.000000, 2.000000, 0.000000)
    z = ex[1][1] * ex[2][3]
    DLAM  += -45.099 * z.imag
    DS    += -0.02 * z.imag
    SINPI += -0.0010 * z.real

    # AddSol(-0.179000, -9.520000, 0.000000, -0.083300, 1.000000, 0.000000, 2.000000, -2.000000)
    z = ex[1][1] * ex[2][3] * ex[-2][4]
    DLAM  += -0.179 * z.imag
    DS    += -9.52 * z.imag
    SINPI += -0.0833 * z.real

    # AddSol(-0.301000, -0.330000, 0.000000, 0.001400, 1.000000, 0.000000, 2.000000, -4.000000)
    z = ex[1][1] * ex[2][3] * ex[-4][4]
    DLAM  += -0.301 * z.imag
    DS    += -0.33 * z.imag
    SINPI += 0.0014 * z.real

    # AddSol(-6.382000, -3.370000, 0.000000, -0.048100, 1.000000, 0.000000, -2.000000, 2.000000)
    z = ex[1][1] * ex[-2][3] * ex[2][4]
    DLAM  += -6.382 * z.imag
    DS    += -3.37 * z.imag
    SINPI += -0.0481 * z.real

    # AddSol(39.528000, 85.130000, 0.000000, -0.713600, 1.000000, 0.000000, -2.000000, 0.000000)
    z = ex[1][1] * ex[-2][3]
    DLAM  += 39.528 * z.imag
    DS    += 85.13 * z.imag
    SINPI += -0.7136 * z.real

    # AddSol(9.366000, 0.710000, 0.000000, -0.011200, 1.000000, 0.000000, -2.000000, -2.000000)
    z = ex[1][1] * ex[-2][3] * ex[-2][4]
    DLAM  += 9.366 * z.imag
    DS    += 0.71 * z.imag
    SINPI += -0.0112 * z.real

    # AddSol(0.202000, 0.020000, 0.000000, 0.000000, 1.000000, 0.000000, -2.000000, -4.000000)
    z = ex[1][1] * ex[-2][3] * ex[-4][4]
    DLAM  += 0.202 * z.imag
    DS    += 0.02 * z.imag

    # AddSol(0.415000, 0.100000, 0.000000, 0.001300, 0.000000, 1.000000, 2.000000, 0.000000)
    z = ex[1][2] * ex[2][3]
    DLAM  += 0.415 * z.imag
    DS    += 0.10 * z.imag
    SINPI += 0.0013 * z.real

    # AddSol(-2.152000, -2.260000, 0.000000, -0.006600, 0.000000, 1.000000, 2.000000, -2.000000)
    z = ex[1][2] * ex[2][3] * ex[-2][4]
    DLAM  += -2.152 * z.imag
    DS    += -2.26 * z.imag
    SINPI += -0.0066 * z.real

    # AddSol(-1.440000, -1.300000, 0.000000, 0.001400, 0.000000, 1.000000, -2.000000, 2.000000)
    z = ex[1][2] * ex[-2][3] * ex[2][4]
    DLAM  += -1.440 * z.imag
    DS    += -1.30 * z.imag
    SINPI += 0.0014 * z.real

    # AddSol(0.384000, -0.040000, 0.000000, 0.000000, 0.000000, 1.000000, -2.000000, -2.000000)
    z = ex[1][2] * ex[-2][3] * ex[-2][4]
    DLAM  += 0.384 * z.imag
    DS    += -0.04 * z.imag

    # AddSol(1.938000, 3.600000, -0.145000, 0.040100, 4.000000, 0.000000, 0.000000, 0.000000)
    z = ex[4][1]
    DLAM  += 1.938 * z.imag
    DS    += 3.60 * z.imag
    GAM1C += -0.145 * z.real
    SINPI += 0.0401 * z.real

    # AddSol(-0.952000, -1.580000, 0.052000, -0.013000, 4.000000, 0.000000, 0.000000, -2.000000)
    z = ex[4][1] * ex[-2][4]
    DLAM  += -0.952 * z.imag
    DS    += -1.58 * z.imag
    GAM1C += 0.052 * z.real
    SINPI += -0.0130 * z.real

    # AddSol(-0.551000, -0.940000, 0.032000, -0.009700, 3.000000, 1.000000, 0.000000, 0.000000)
    z = ex[3][1] * ex[1][2]
    DLAM  += -0.551 * z.imag
    DS    += -0.94 * z.imag
    GAM1C += 0.032 * z.real
    SINPI += -0.0097 * z.real

    # AddSol(-0.482000, -0.570000, 0.005000, -0.004500, 3.000000, 1.000000, 0.000000, -2.000000)
    z = ex[3][1] * ex[1][2] * ex[-2][4]
    DLAM  += -0.482 * z.imag
    DS    += -0.57 * z.imag
    GAM1C += 0.005 * z.real
    SINPI += -0.0045 * z.real

    # AddSol(0.681000, 0.960000, -0.026000, 0.011500, 3.000000, -1.000000, 0.000000, 0.000000)
    z = ex[3][1] * ex[-1][2]
    DLAM  += 0.681 * z.imag
    DS    += 0.96 * z.imag
    GAM1C += -0.026 * z.real
    SINPI += 0.0115 * z.real

    # AddSol(-0.297000, -0.270000, 0.002000, -0.000900, 2.000000, 2.000000, 0.000000, -2.000000)
    z = ex[2][1] * ex[2][2] * ex[-2][4]
    DLAM  += -0.297 * z.imag
    DS    += -0.27 * z.imag
    GAM1C += 0.002 * z.real
    SINPI += -0.0009 * z.real

    # AddSol(0.254000, 0.210000, -0.003000, 0.000000, 2.000000, -2.000000, 0.000000, -2.000000)
    z = ex[2][1] * ex[-2][2] * ex[-2][4]
    DLAM  += 0.254 * z.imag
    DS    += 0.21 * z.imag
    GAM1C += -0.003 * z.real

    # AddSol(-0.250000, -0.220000, 0.004000, 0.001400, 1.000000, 3.000000, 0.000000, -2.000000)
    z = ex[1][1] * ex[3][2] * ex[-2][4]
    DLAM  += -0.250 * z.imag
    DS    += -0.22 * z.imag
    GAM1C += 0.004 * z.real
    SINPI += 0.0014 * z.real

    # AddSol(-3.996000, 0.000000, 0.000000, 0.000400, 2.000000, 0.000000, 2.000000, 0.000000)
    z = ex[2][1] * ex[2][3]
    DLAM  += -3.996 * z.imag
    SINPI += 0.0004 * z.real

    # AddSol(0.557000, -0.750000, 0.000000, -0.009000, 2.000000, 0.000000, 2.000000, -2.000000)
    z = ex[2][1] * ex[2][3] * ex[-2][4]
    DLAM  += 0.557 * z.imag
    DS    += -0.75 * z.imag
    SINPI += -0.0090 * z.real

    # AddSol(-0.459000, -0.380000, 0.000000, -0.005300, 2.000000, 0.000000, -2.000000, 2.000000)
    z = ex[2][1] * ex[-2][3] * ex[2][4]
    DLAM  += -0.459 * z.imag
    DS    += -0.38 * z.imag
    SINPI += -0.0053 * z.real

    # AddSol(-1.298000, 0.740000, 0.000000, 0.000400, 2.000000, 0.000000, -2.000000, 0.000000)
    z = ex[2][1] * ex[-2][3]
    DLAM  += -1.298 * z.imag
    DS    += 0.74 * z.imag
    SINPI += 0.0004 * z.real

    # AddSol(0.538000, 1.140000, 0.000000, -0.014100, 2.000000, 0.000000, -2.000000, -2.000000)
    z = ex[2][1] * ex[-2][3] * ex[-2][4]
    DLAM  += 0.538 * z.imag
    DS    += 1.14 * z.imag
    SINPI += -0.0141 * z.real

    # AddSol(0.263000, 0.020000, 0.000000, 0.000000, 1.000000, 1.000000, 2.000000, 0.000000)
    z = ex[1][1] * ex[1][2] * ex[2][3]
    DLAM  += 0.263 * z.imag
    DS    += 0.02 * z.imag

    # AddSol(0.426000, 0.070000, 0.000000, -0.000600, 1.000000, 1.000000, -2.000000, -2.000000)
    z = ex[1][1] * ex[1][2] * ex[-2][3] * ex[-2][4]
    DLAM  += 0.426 * z.imag
    DS    += 0.07 * z.imag
    SINPI += -0.0006 * z.real

    # AddSol(-0.304000, 0.030000, 0.000000, 0.000300, 1.000000, -1.000000, 2.000000, 0.000000)
    z = ex[1][1] * ex[-1][2] * ex[2][3]
    DLAM  += -0.304 * z.imag
    DS    += 0.03 * z.imag
    SINPI += 0.0003 * z.real

    # AddSol(-0.372000, -0.190000, 0.000000, -0.002700, 1.000000, -1.000000, -2.000000, 2.000000)
    z = ex[1][1] * ex[-1][2] * ex[-2][3] * ex[2][4]
    DLAM  += -0.372 * z.imag
    DS    += -0.19 * z.imag
    SINPI += -0.0027 * z.real

    # AddSol(0.418000, 0.000000, 0.000000, 0.000000, 0.000000, 0.000000, 4.000000, 0.000000)
    z = ex[4][3]
    DLAM  += 0.418 * z.imag

    # AddSol(-0.330000, -0.040000, 0.000000, 0.000000, 3.000000, 0.000000, 2.000000, 0.000000)
    z = ex[3][1] * ex[2][3]
    DLAM  += -0.330 * z.imag
    DS    += -0.04 * z.imag


    def ADDN(coeffn: float, p: int, q: int, r: int, s: int) -> float:
        return coeffn * (ex[p][1] * ex[q][2] * ex[r][3] * ex[s][4]).imag

    N = (
        ADDN(-526.069, 0, 0,1,-2) +
        ADDN(  -3.352, 0, 0,1,-4) +
        ADDN( +44.297,+1, 0,1,-2) +
        ADDN(  -6.000,+1, 0,1,-4) +
        ADDN( +20.599,-1, 0,1, 0) +
        ADDN( -30.598,-1, 0,1,-2) +
        ADDN( -24.649,-2, 0,1, 0) +
        ADDN(  -2.000,-2, 0,1,-2) +
        ADDN( -22.571, 0,+1,1,-2) +
        ADDN( +10.985, 0,-1,1,-2)
    )

    DLAM += (
        +0.82*Sine(0.7736  -62.5512*T)+0.31*Sine(0.0466 -125.1025*T)
        +0.35*Sine(0.5785  -25.1042*T)+0.66*Sine(0.4591+1335.8075*T)
        +0.64*Sine(0.3130  -91.5680*T)+1.14*Sine(0.1480+1331.2898*T)
        +0.21*Sine(0.5918+1056.5859*T)+0.44*Sine(0.5784+1322.8595*T)
        +0.24*Sine(0.2275   -5.7374*T)+0.28*Sine(0.2965   +2.6929*T)
        +0.33*Sine(0.3132   +6.3368*T)
    )
    S = F + DS/_ARC
    lat_seconds = (1.000002708 + 139.978*DGAM)*(18518.511+1.189+GAM1C)*math.sin(S) - 6.24*math.sin(3*S) + N
    return _moonpos(
        _PI2 * Frac((L0+DLAM/_ARC) / _PI2),
        (math.pi / (180 * 3600)) * lat_seconds,
        (_ARC * _EARTH_EQUATORIAL_RADIUS_AU) / (0.999953253 * SINPI)
    )

def GeoMoon(time: Time) -> Vector:
    """Calculates equatorial geocentric position of the Moon at a given time.

    Given a time of observation, calculates the Moon's position as a vector.
    The vector gives the location of the Moon's center relative to the Earth's center
    with x-, y-, and z-components measured in astronomical units.
    The coordinates are oriented with respect to the Earth's equator at the J2000 epoch.
    In Astronomy Engine, this orientation is called EQJ.

    This algorithm is based on the Nautical Almanac Office's *Improved Lunar Ephemeris* of 1954,
    which in turn derives from E. W. Brown's lunar theories from the early twentieth century.
    It is adapted from Turbo Pascal code from the book
    [Astronomy on the Personal Computer](https://www.springer.com/us/book/9783540672210)
    by Montenbruck and Pfleger.

    Parameters
    ----------
    time : Time
        The date and time for which to calculate the Moon's position.

    Returns
    -------
    Vector
        The Moon's position as a vector in J2000 Cartesian equatorial coordinates (EQJ).
    """
    m = _CalcMoon(time)

    # Convert geocentric ecliptic spherical coordinates to Cartesian coordinates.
    dist_cos_lat = m.distance_au * math.cos(m.geo_eclip_lat)
    gepos = [
        dist_cos_lat * math.cos(m.geo_eclip_lon),
        dist_cos_lat * math.sin(m.geo_eclip_lon),
        m.distance_au * math.sin(m.geo_eclip_lat)
    ]

    # Convert ecliptic coordinates to equatorial coordinates, both in mean equinox of date.
    mpos1 = _ecl2equ_vec(time, gepos)

    # Convert from mean equinox of date to J2000.
    mpos2 = _precession(mpos1, time, _PrecessDir.Into2000)
    return Vector(mpos2[0], mpos2[1], mpos2[2], time)


def GeoMoonState(time: Time) -> StateVector:
    """Calculates equatorial geocentric position and velocity of the Moon at a given time.

    Given a time of observation, calculates the Moon's position and velocity vectors.
    The position and velocity are of the Moon's center relative to the Earth's center.
    The position (x, y, z) components are expressed in AU (astronomical units).
    The velocity (vx, vy, vz) components are expressed in AU/day.
    The coordinates are oriented with respect to the Earth's equator at the J2000 epoch.
    In Astronomy Engine, this orientation is called EQJ.
    If you need the Moon's position only, and not its velocity,
    it is much more efficient to use #GeoMoon instead.

    Parameters
    ----------
    time : Time
        The date and time for which to calculate the Moon's position and velocity.

    Returns
    -------
    StateVector
        The Moon's position and velocity vectors in J2000 equatorial coordinates (EQJ).
    """
    # This is a hack, because trying to figure out how to derive a time
    # derivative for CalcMoon() would be extremely painful!
    # Calculate just before and just after the given time.
    # Average to find position, subtract to find velocity.
    dt = 1.0e-5   # 0.864 seconds
    t1 = time.AddDays(-dt)
    t2 = time.AddDays(+dt)
    r1 = GeoMoon(t1)
    r2 = GeoMoon(t2)
    return StateVector(
        (r1.x + r2.x) / 2,
        (r1.y + r2.y) / 2,
        (r1.z + r2.z) / 2,
        (r2.x - r1.x) / (2 * dt),
        (r2.y - r1.y) / (2 * dt),
        (r2.z - r1.z) / (2 * dt),
        time
    )


def GeoEmbState(time: Time) -> StateVector:
    """Calculates the geocentric position and velocity of the Earth/Moon barycenter.

    Given a time of observation, calculates the geocentric position and velocity vectors
    of the Earth/Moon barycenter (EMB).
    The position (x, y, z) components are expressed in AU (astronomical units).
    The velocity (vx, vy, vz) components are expressed in AU/day.

    Parameters
    ----------
    time : Time
        The date and time for which to calculate the EMB's geocentric state.

    Returns
    -------
    StateVector
        The EMB's position and velocity vectors in J2000 equatorial coordinates.
    """
    s = GeoMoonState(time)
    d = 1.0 + _EARTH_MOON_MASS_RATIO
    return StateVector(s.x/d, s.y/d, s.z/d, s.vx/d, s.vy/d, s.vz/d, time)

# END CalcMoon
#----------------------------------------------------------------------------
# BEGIN VSOP

class _vsop_series_t:
    def __init__(self, termList: List[Tuple[float, float, float]]) -> None:
        self.termList = termList

class _vsop_formula_t:
    def __init__(self, seriesList: List[_vsop_series_t]) -> None:
        self.seriesList = seriesList

class _vsop_model_t:
    def __init__(self, lon: _vsop_formula_t, lat: _vsop_formula_t, rad: _vsop_formula_t) -> None:
        self.lon = lon
        self.lat = lat
        self.rad = rad

_vsop: List[_vsop_model_t] = [
_vsop_model_t(    # Mercury
  _vsop_formula_t([
    _vsop_series_t([
      (4.40250710144, 0.00000000000, 0.00000000000),
      (0.40989414977, 1.48302034195, 26087.90314157420),
      (0.05046294200, 4.47785489551, 52175.80628314840),
      (0.00855346844, 1.16520322459, 78263.70942472259),
      (0.00165590362, 4.11969163423, 104351.61256629678),
      (0.00034561897, 0.77930768443, 130439.51570787099),
      (0.00007583476, 3.71348404924, 156527.41884944518)
    ]),
    _vsop_series_t([
      (26087.90313685529, 0.00000000000, 0.00000000000),
      (0.01131199811, 6.21874197797, 26087.90314157420),
      (0.00292242298, 3.04449355541, 52175.80628314840),
      (0.00075775081, 6.08568821653, 78263.70942472259),
      (0.00019676525, 2.80965111777, 104351.61256629678)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.11737528961, 1.98357498767, 26087.90314157420),
      (0.02388076996, 5.03738959686, 52175.80628314840),
      (0.01222839532, 3.14159265359, 0.00000000000),
      (0.00543251810, 1.79644363964, 78263.70942472259),
      (0.00129778770, 4.83232503958, 104351.61256629678),
      (0.00031866927, 1.58088495658, 130439.51570787099),
      (0.00007963301, 4.60972126127, 156527.41884944518)
    ]),
    _vsop_series_t([
      (0.00274646065, 3.95008450011, 26087.90314157420),
      (0.00099737713, 3.14159265359, 0.00000000000)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.39528271651, 0.00000000000, 0.00000000000),
      (0.07834131818, 6.19233722598, 26087.90314157420),
      (0.00795525558, 2.95989690104, 52175.80628314840),
      (0.00121281764, 6.01064153797, 78263.70942472259),
      (0.00021921969, 2.77820093972, 104351.61256629678),
      (0.00004354065, 5.82894543774, 130439.51570787099)
    ]),
    _vsop_series_t([
      (0.00217347740, 4.65617158665, 26087.90314157420),
      (0.00044141826, 1.42385544001, 52175.80628314840)
    ])
  ])
),
_vsop_model_t(    # Venus
  _vsop_formula_t([
    _vsop_series_t([
      (3.17614666774, 0.00000000000, 0.00000000000),
      (0.01353968419, 5.59313319619, 10213.28554621100),
      (0.00089891645, 5.30650047764, 20426.57109242200),
      (0.00005477194, 4.41630661466, 7860.41939243920),
      (0.00003455741, 2.69964447820, 11790.62908865880),
      (0.00002372061, 2.99377542079, 3930.20969621960),
      (0.00001317168, 5.18668228402, 26.29831979980),
      (0.00001664146, 4.25018630147, 1577.34354244780),
      (0.00001438387, 4.15745084182, 9683.59458111640),
      (0.00001200521, 6.15357116043, 30639.85663863300)
    ]),
    _vsop_series_t([
      (10213.28554621638, 0.00000000000, 0.00000000000),
      (0.00095617813, 2.46406511110, 10213.28554621100),
      (0.00007787201, 0.62478482220, 20426.57109242200)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.05923638472, 0.26702775812, 10213.28554621100),
      (0.00040107978, 1.14737178112, 20426.57109242200),
      (0.00032814918, 3.14159265359, 0.00000000000)
    ]),
    _vsop_series_t([
      (0.00287821243, 1.88964962838, 10213.28554621100)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.72334820891, 0.00000000000, 0.00000000000),
      (0.00489824182, 4.02151831717, 10213.28554621100),
      (0.00001658058, 4.90206728031, 20426.57109242200),
      (0.00001378043, 1.12846591367, 11790.62908865880),
      (0.00001632096, 2.84548795207, 7860.41939243920),
      (0.00000498395, 2.58682193892, 9683.59458111640),
      (0.00000221985, 2.01346696541, 19367.18916223280),
      (0.00000237454, 2.55136053886, 15720.83878487840)
    ]),
    _vsop_series_t([
      (0.00034551041, 0.89198706276, 10213.28554621100)
    ])
  ])
),
_vsop_model_t(    # Earth
  _vsop_formula_t([
    _vsop_series_t([
      (1.75347045673, 0.00000000000, 0.00000000000),
      (0.03341656453, 4.66925680415, 6283.07584999140),
      (0.00034894275, 4.62610242189, 12566.15169998280),
      (0.00003417572, 2.82886579754, 3.52311834900),
      (0.00003497056, 2.74411783405, 5753.38488489680),
      (0.00003135899, 3.62767041756, 77713.77146812050),
      (0.00002676218, 4.41808345438, 7860.41939243920),
      (0.00002342691, 6.13516214446, 3930.20969621960),
      (0.00001273165, 2.03709657878, 529.69096509460),
      (0.00001324294, 0.74246341673, 11506.76976979360),
      (0.00000901854, 2.04505446477, 26.29831979980),
      (0.00001199167, 1.10962946234, 1577.34354244780),
      (0.00000857223, 3.50849152283, 398.14900340820),
      (0.00000779786, 1.17882681962, 5223.69391980220),
      (0.00000990250, 5.23268072088, 5884.92684658320),
      (0.00000753141, 2.53339052847, 5507.55323866740),
      (0.00000505267, 4.58292599973, 18849.22754997420),
      (0.00000492392, 4.20505711826, 775.52261132400),
      (0.00000356672, 2.91954114478, 0.06731030280),
      (0.00000284125, 1.89869240932, 796.29800681640),
      (0.00000242879, 0.34481445893, 5486.77784317500),
      (0.00000317087, 5.84901948512, 11790.62908865880),
      (0.00000271112, 0.31486255375, 10977.07880469900),
      (0.00000206217, 4.80646631478, 2544.31441988340),
      (0.00000205478, 1.86953770281, 5573.14280143310),
      (0.00000202318, 2.45767790232, 6069.77675455340),
      (0.00000126225, 1.08295459501, 20.77539549240),
      (0.00000155516, 0.83306084617, 213.29909543800)
    ]),
    _vsop_series_t([
      (6283.07584999140, 0.00000000000, 0.00000000000),
      (0.00206058863, 2.67823455808, 6283.07584999140),
      (0.00004303419, 2.63512233481, 12566.15169998280)
    ]),
    _vsop_series_t([
      (0.00008721859, 1.07253635559, 6283.07584999140)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
    ]),
    _vsop_series_t([
      (0.00227777722, 3.41376620530, 6283.07584999140),
      (0.00003805678, 3.37063423795, 12566.15169998280)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (1.00013988784, 0.00000000000, 0.00000000000),
      (0.01670699632, 3.09846350258, 6283.07584999140),
      (0.00013956024, 3.05524609456, 12566.15169998280),
      (0.00003083720, 5.19846674381, 77713.77146812050),
      (0.00001628463, 1.17387558054, 5753.38488489680),
      (0.00001575572, 2.84685214877, 7860.41939243920),
      (0.00000924799, 5.45292236722, 11506.76976979360),
      (0.00000542439, 4.56409151453, 3930.20969621960),
      (0.00000472110, 3.66100022149, 5884.92684658320),
      (0.00000085831, 1.27079125277, 161000.68573767410),
      (0.00000057056, 2.01374292245, 83996.84731811189),
      (0.00000055736, 5.24159799170, 71430.69561812909),
      (0.00000174844, 3.01193636733, 18849.22754997420),
      (0.00000243181, 4.27349530790, 11790.62908865880)
    ]),
    _vsop_series_t([
      (0.00103018607, 1.10748968172, 6283.07584999140),
      (0.00001721238, 1.06442300386, 12566.15169998280)
    ]),
    _vsop_series_t([
      (0.00004359385, 5.78455133808, 6283.07584999140)
    ])
  ])
),
_vsop_model_t(    # Mars
  _vsop_formula_t([
    _vsop_series_t([
      (6.20347711581, 0.00000000000, 0.00000000000),
      (0.18656368093, 5.05037100270, 3340.61242669980),
      (0.01108216816, 5.40099836344, 6681.22485339960),
      (0.00091798406, 5.75478744667, 10021.83728009940),
      (0.00027744987, 5.97049513147, 3.52311834900),
      (0.00010610235, 2.93958560338, 2281.23049651060),
      (0.00012315897, 0.84956094002, 2810.92146160520),
      (0.00008926784, 4.15697846427, 0.01725365220),
      (0.00008715691, 6.11005153139, 13362.44970679920),
      (0.00006797556, 0.36462229657, 398.14900340820),
      (0.00007774872, 3.33968761376, 5621.84292321040),
      (0.00003575078, 1.66186505710, 2544.31441988340),
      (0.00004161108, 0.22814971327, 2942.46342329160),
      (0.00003075252, 0.85696614132, 191.44826611160),
      (0.00002628117, 0.64806124465, 3337.08930835080),
      (0.00002937546, 6.07893711402, 0.06731030280),
      (0.00002389414, 5.03896442664, 796.29800681640),
      (0.00002579844, 0.02996736156, 3344.13554504880),
      (0.00001528141, 1.14979301996, 6151.53388830500),
      (0.00001798806, 0.65634057445, 529.69096509460),
      (0.00001264357, 3.62275122593, 5092.15195811580),
      (0.00001286228, 3.06796065034, 2146.16541647520),
      (0.00001546404, 2.91579701718, 1751.53953141600),
      (0.00001024902, 3.69334099279, 8962.45534991020),
      (0.00000891566, 0.18293837498, 16703.06213349900),
      (0.00000858759, 2.40093811940, 2914.01423582380),
      (0.00000832715, 2.46418619474, 3340.59517304760),
      (0.00000832720, 4.49495782139, 3340.62968035200),
      (0.00000712902, 3.66335473479, 1059.38193018920),
      (0.00000748723, 3.82248614017, 155.42039943420),
      (0.00000723861, 0.67497311481, 3738.76143010800),
      (0.00000635548, 2.92182225127, 8432.76438481560),
      (0.00000655162, 0.48864064125, 3127.31333126180),
      (0.00000550474, 3.81001042328, 0.98032106820),
      (0.00000552750, 4.47479317037, 1748.01641306700),
      (0.00000425966, 0.55364317304, 6283.07584999140),
      (0.00000415131, 0.49662285038, 213.29909543800),
      (0.00000472167, 3.62547124025, 1194.44701022460),
      (0.00000306551, 0.38052848348, 6684.74797174860),
      (0.00000312141, 0.99853944405, 6677.70173505060),
      (0.00000293198, 4.22131299634, 20.77539549240),
      (0.00000302375, 4.48618007156, 3532.06069281140),
      (0.00000274027, 0.54222167059, 3340.54511639700),
      (0.00000281079, 5.88163521788, 1349.86740965880),
      (0.00000231183, 1.28242156993, 3870.30339179440),
      (0.00000283602, 5.76885434940, 3149.16416058820),
      (0.00000236117, 5.75503217933, 3333.49887969900),
      (0.00000274033, 0.13372524985, 3340.67973700260),
      (0.00000299395, 2.78323740866, 6254.62666252360)
    ]),
    _vsop_series_t([
      (3340.61242700512, 0.00000000000, 0.00000000000),
      (0.01457554523, 3.60433733236, 3340.61242669980),
      (0.00168414711, 3.92318567804, 6681.22485339960),
      (0.00020622975, 4.26108844583, 10021.83728009940),
      (0.00003452392, 4.73210393190, 3.52311834900),
      (0.00002586332, 4.60670058555, 13362.44970679920),
      (0.00000841535, 4.45864030426, 2281.23049651060)
    ]),
    _vsop_series_t([
      (0.00058152577, 2.04961712429, 3340.61242669980),
      (0.00013459579, 2.45738706163, 6681.22485339960)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.03197134986, 3.76832042431, 3340.61242669980),
      (0.00298033234, 4.10616996305, 6681.22485339960),
      (0.00289104742, 0.00000000000, 0.00000000000),
      (0.00031365539, 4.44651053090, 10021.83728009940),
      (0.00003484100, 4.78812549260, 13362.44970679920)
    ]),
    _vsop_series_t([
      (0.00217310991, 6.04472194776, 3340.61242669980),
      (0.00020976948, 3.14159265359, 0.00000000000),
      (0.00012834709, 1.60810667915, 6681.22485339960)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (1.53033488271, 0.00000000000, 0.00000000000),
      (0.14184953160, 3.47971283528, 3340.61242669980),
      (0.00660776362, 3.81783443019, 6681.22485339960),
      (0.00046179117, 4.15595316782, 10021.83728009940),
      (0.00008109733, 5.55958416318, 2810.92146160520),
      (0.00007485318, 1.77239078402, 5621.84292321040),
      (0.00005523191, 1.36436303770, 2281.23049651060),
      (0.00003825160, 4.49407183687, 13362.44970679920),
      (0.00002306537, 0.09081579001, 2544.31441988340),
      (0.00001999396, 5.36059617709, 3337.08930835080),
      (0.00002484394, 4.92545639920, 2942.46342329160),
      (0.00001960195, 4.74249437639, 3344.13554504880),
      (0.00001167119, 2.11260868341, 5092.15195811580),
      (0.00001102816, 5.00908403998, 398.14900340820),
      (0.00000899066, 4.40791133207, 529.69096509460),
      (0.00000992252, 5.83861961952, 6151.53388830500),
      (0.00000807354, 2.10217065501, 1059.38193018920),
      (0.00000797915, 3.44839203899, 796.29800681640),
      (0.00000740975, 1.49906336885, 2146.16541647520)
    ]),
    _vsop_series_t([
      (0.01107433345, 2.03250524857, 3340.61242669980),
      (0.00103175887, 2.37071847807, 6681.22485339960),
      (0.00012877200, 0.00000000000, 0.00000000000),
      (0.00010815880, 2.70888095665, 10021.83728009940)
    ]),
    _vsop_series_t([
      (0.00044242249, 0.47930604954, 3340.61242669980),
      (0.00008138042, 0.86998389204, 6681.22485339960)
    ])
  ])
),
_vsop_model_t(    # Jupiter
  _vsop_formula_t([
    _vsop_series_t([
      (0.59954691494, 0.00000000000, 0.00000000000),
      (0.09695898719, 5.06191793158, 529.69096509460),
      (0.00573610142, 1.44406205629, 7.11354700080),
      (0.00306389205, 5.41734730184, 1059.38193018920),
      (0.00097178296, 4.14264726552, 632.78373931320),
      (0.00072903078, 3.64042916389, 522.57741809380),
      (0.00064263975, 3.41145165351, 103.09277421860),
      (0.00039806064, 2.29376740788, 419.48464387520),
      (0.00038857767, 1.27231755835, 316.39186965660),
      (0.00027964629, 1.78454591820, 536.80451209540),
      (0.00013589730, 5.77481040790, 1589.07289528380),
      (0.00008246349, 3.58227925840, 206.18554843720),
      (0.00008768704, 3.63000308199, 949.17560896980),
      (0.00007368042, 5.08101194270, 735.87651353180),
      (0.00006263150, 0.02497628807, 213.29909543800),
      (0.00006114062, 4.51319998626, 1162.47470440780),
      (0.00004905396, 1.32084470588, 110.20632121940),
      (0.00005305285, 1.30671216791, 14.22709400160),
      (0.00005305441, 4.18625634012, 1052.26838318840),
      (0.00004647248, 4.69958103684, 3.93215326310),
      (0.00003045023, 4.31676431084, 426.59819087600),
      (0.00002609999, 1.56667394063, 846.08283475120),
      (0.00002028191, 1.06376530715, 3.18139373770),
      (0.00001764763, 2.14148655117, 1066.49547719000),
      (0.00001722972, 3.88036268267, 1265.56747862640),
      (0.00001920945, 0.97168196472, 639.89728631400),
      (0.00001633223, 3.58201833555, 515.46387109300),
      (0.00001431999, 4.29685556046, 625.67019231240),
      (0.00000973272, 4.09764549134, 95.97922721780)
    ]),
    _vsop_series_t([
      (529.69096508814, 0.00000000000, 0.00000000000),
      (0.00489503243, 4.22082939470, 529.69096509460),
      (0.00228917222, 6.02646855621, 7.11354700080),
      (0.00030099479, 4.54540782858, 1059.38193018920),
      (0.00020720920, 5.45943156902, 522.57741809380),
      (0.00012103653, 0.16994816098, 536.80451209540),
      (0.00006067987, 4.42422292017, 103.09277421860),
      (0.00005433968, 3.98480737746, 419.48464387520),
      (0.00004237744, 5.89008707199, 14.22709400160)
    ]),
    _vsop_series_t([
      (0.00047233601, 4.32148536482, 7.11354700080),
      (0.00030649436, 2.92977788700, 529.69096509460),
      (0.00014837605, 3.14159265359, 0.00000000000)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.02268615702, 3.55852606721, 529.69096509460),
      (0.00109971634, 3.90809347197, 1059.38193018920),
      (0.00110090358, 0.00000000000, 0.00000000000),
      (0.00008101428, 3.60509572885, 522.57741809380),
      (0.00006043996, 4.25883108339, 1589.07289528380),
      (0.00006437782, 0.30627119215, 536.80451209540)
    ]),
    _vsop_series_t([
      (0.00078203446, 1.52377859742, 529.69096509460)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (5.20887429326, 0.00000000000, 0.00000000000),
      (0.25209327119, 3.49108639871, 529.69096509460),
      (0.00610599976, 3.84115365948, 1059.38193018920),
      (0.00282029458, 2.57419881293, 632.78373931320),
      (0.00187647346, 2.07590383214, 522.57741809380),
      (0.00086792905, 0.71001145545, 419.48464387520),
      (0.00072062974, 0.21465724607, 536.80451209540),
      (0.00065517248, 5.97995884790, 316.39186965660),
      (0.00029134542, 1.67759379655, 103.09277421860),
      (0.00030135335, 2.16132003734, 949.17560896980),
      (0.00023453271, 3.54023522184, 735.87651353180),
      (0.00022283743, 4.19362594399, 1589.07289528380),
      (0.00023947298, 0.27458037480, 7.11354700080),
      (0.00013032614, 2.96042965363, 1162.47470440780),
      (0.00009703360, 1.90669633585, 206.18554843720),
      (0.00012749023, 2.71550286592, 1052.26838318840),
      (0.00007057931, 2.18184839926, 1265.56747862640),
      (0.00006137703, 6.26418240033, 846.08283475120),
      (0.00002616976, 2.00994012876, 1581.95934828300)
    ]),
    _vsop_series_t([
      (0.01271801520, 2.64937512894, 529.69096509460),
      (0.00061661816, 3.00076460387, 1059.38193018920),
      (0.00053443713, 3.89717383175, 522.57741809380),
      (0.00031185171, 4.88276958012, 536.80451209540),
      (0.00041390269, 0.00000000000, 0.00000000000)
    ])
  ])
),
_vsop_model_t(    # Saturn
  _vsop_formula_t([
    _vsop_series_t([
      (0.87401354025, 0.00000000000, 0.00000000000),
      (0.11107659762, 3.96205090159, 213.29909543800),
      (0.01414150957, 4.58581516874, 7.11354700080),
      (0.00398379389, 0.52112032699, 206.18554843720),
      (0.00350769243, 3.30329907896, 426.59819087600),
      (0.00206816305, 0.24658372002, 103.09277421860),
      (0.00079271300, 3.84007056878, 220.41264243880),
      (0.00023990355, 4.66976924553, 110.20632121940),
      (0.00016573588, 0.43719228296, 419.48464387520),
      (0.00014906995, 5.76903183869, 316.39186965660),
      (0.00015820290, 0.93809155235, 632.78373931320),
      (0.00014609559, 1.56518472000, 3.93215326310),
      (0.00013160301, 4.44891291899, 14.22709400160),
      (0.00015053543, 2.71669915667, 639.89728631400),
      (0.00013005299, 5.98119023644, 11.04570026390),
      (0.00010725067, 3.12939523827, 202.25339517410),
      (0.00005863206, 0.23656938524, 529.69096509460),
      (0.00005227757, 4.20783365759, 3.18139373770),
      (0.00006126317, 1.76328667907, 277.03499374140),
      (0.00005019687, 3.17787728405, 433.71173787680),
      (0.00004592550, 0.61977744975, 199.07200143640),
      (0.00004005867, 2.24479718502, 63.73589830340),
      (0.00002953796, 0.98280366998, 95.97922721780),
      (0.00003873670, 3.22283226966, 138.51749687070),
      (0.00002461186, 2.03163875071, 735.87651353180),
      (0.00003269484, 0.77492638211, 949.17560896980),
      (0.00001758145, 3.26580109940, 522.57741809380),
      (0.00001640172, 5.50504453050, 846.08283475120),
      (0.00001391327, 4.02333150505, 323.50541665740),
      (0.00001580648, 4.37265307169, 309.27832265580),
      (0.00001123498, 2.83726798446, 415.55249061210),
      (0.00001017275, 3.71700135395, 227.52618943960),
      (0.00000848642, 3.19150170830, 209.36694217490)
    ]),
    _vsop_series_t([
      (213.29909521690, 0.00000000000, 0.00000000000),
      (0.01297370862, 1.82834923978, 213.29909543800),
      (0.00564345393, 2.88499717272, 7.11354700080),
      (0.00093734369, 1.06311793502, 426.59819087600),
      (0.00107674962, 2.27769131009, 206.18554843720),
      (0.00040244455, 2.04108104671, 220.41264243880),
      (0.00019941774, 1.27954390470, 103.09277421860),
      (0.00010511678, 2.74880342130, 14.22709400160),
      (0.00006416106, 0.38238295041, 639.89728631400),
      (0.00004848994, 2.43037610229, 419.48464387520),
      (0.00004056892, 2.92133209468, 110.20632121940),
      (0.00003768635, 3.64965330780, 3.93215326310)
    ]),
    _vsop_series_t([
      (0.00116441330, 1.17988132879, 7.11354700080),
      (0.00091841837, 0.07325195840, 213.29909543800),
      (0.00036661728, 0.00000000000, 0.00000000000),
      (0.00015274496, 4.06493179167, 206.18554843720)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.04330678039, 3.60284428399, 213.29909543800),
      (0.00240348302, 2.85238489373, 426.59819087600),
      (0.00084745939, 0.00000000000, 0.00000000000),
      (0.00030863357, 3.48441504555, 220.41264243880),
      (0.00034116062, 0.57297307557, 206.18554843720),
      (0.00014734070, 2.11846596715, 639.89728631400),
      (0.00009916667, 5.79003188904, 419.48464387520),
      (0.00006993564, 4.73604689720, 7.11354700080),
      (0.00004807588, 5.43305312061, 316.39186965660)
    ]),
    _vsop_series_t([
      (0.00198927992, 4.93901017903, 213.29909543800),
      (0.00036947916, 3.14159265359, 0.00000000000),
      (0.00017966989, 0.51979431110, 426.59819087600)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (9.55758135486, 0.00000000000, 0.00000000000),
      (0.52921382865, 2.39226219573, 213.29909543800),
      (0.01873679867, 5.23549604660, 206.18554843720),
      (0.01464663929, 1.64763042902, 426.59819087600),
      (0.00821891141, 5.93520042303, 316.39186965660),
      (0.00547506923, 5.01532618980, 103.09277421860),
      (0.00371684650, 2.27114821115, 220.41264243880),
      (0.00361778765, 3.13904301847, 7.11354700080),
      (0.00140617506, 5.70406606781, 632.78373931320),
      (0.00108974848, 3.29313390175, 110.20632121940),
      (0.00069006962, 5.94099540992, 419.48464387520),
      (0.00061053367, 0.94037691801, 639.89728631400),
      (0.00048913294, 1.55733638681, 202.25339517410),
      (0.00034143772, 0.19519102597, 277.03499374140),
      (0.00032401773, 5.47084567016, 949.17560896980),
      (0.00020936596, 0.46349251129, 735.87651353180),
      (0.00009796004, 5.20477537945, 1265.56747862640),
      (0.00011993338, 5.98050967385, 846.08283475120),
      (0.00020839300, 1.52102476129, 433.71173787680),
      (0.00015298404, 3.05943814940, 529.69096509460),
      (0.00006465823, 0.17732249942, 1052.26838318840),
      (0.00011380257, 1.73105427040, 522.57741809380),
      (0.00003419618, 4.94550542171, 1581.95934828300)
    ]),
    _vsop_series_t([
      (0.06182981340, 0.25843511480, 213.29909543800),
      (0.00506577242, 0.71114625261, 206.18554843720),
      (0.00341394029, 5.79635741658, 426.59819087600),
      (0.00188491195, 0.47215589652, 220.41264243880),
      (0.00186261486, 3.14159265359, 0.00000000000),
      (0.00143891146, 1.40744822888, 7.11354700080)
    ]),
    _vsop_series_t([
      (0.00436902572, 4.78671677509, 213.29909543800)
    ])
  ])
),
_vsop_model_t(    # Uranus
  _vsop_formula_t([
    _vsop_series_t([
      (5.48129294297, 0.00000000000, 0.00000000000),
      (0.09260408234, 0.89106421507, 74.78159856730),
      (0.01504247898, 3.62719260920, 1.48447270830),
      (0.00365981674, 1.89962179044, 73.29712585900),
      (0.00272328168, 3.35823706307, 149.56319713460),
      (0.00070328461, 5.39254450063, 63.73589830340),
      (0.00068892678, 6.09292483287, 76.26607127560),
      (0.00061998615, 2.26952066061, 2.96894541660),
      (0.00061950719, 2.85098872691, 11.04570026390),
      (0.00026468770, 3.14152083966, 71.81265315070),
      (0.00025710476, 6.11379840493, 454.90936652730),
      (0.00021078850, 4.36059339067, 148.07872442630),
      (0.00017818647, 1.74436930289, 36.64856292950),
      (0.00014613507, 4.73732166022, 3.93215326310),
      (0.00011162509, 5.82681796350, 224.34479570190),
      (0.00010997910, 0.48865004018, 138.51749687070),
      (0.00009527478, 2.95516862826, 35.16409022120),
      (0.00007545601, 5.23626582400, 109.94568878850),
      (0.00004220241, 3.23328220918, 70.84944530420),
      (0.00004051900, 2.27755017300, 151.04766984290),
      (0.00003354596, 1.06549007380, 4.45341812490),
      (0.00002926718, 4.62903718891, 9.56122755560),
      (0.00003490340, 5.48306144511, 146.59425171800),
      (0.00003144069, 4.75199570434, 77.75054398390),
      (0.00002922333, 5.35235361027, 85.82729883120),
      (0.00002272788, 4.36600400036, 70.32818044240),
      (0.00002051219, 1.51773566586, 0.11187458460),
      (0.00002148602, 0.60745949945, 38.13303563780),
      (0.00001991643, 4.92437588682, 277.03499374140),
      (0.00001376226, 2.04283539351, 65.22037101170),
      (0.00001666902, 3.62744066769, 380.12776796000),
      (0.00001284107, 3.11347961505, 202.25339517410),
      (0.00001150429, 0.93343589092, 3.18139373770),
      (0.00001533221, 2.58594681212, 52.69019803950),
      (0.00001281604, 0.54271272721, 222.86032299360),
      (0.00001372139, 4.19641530878, 111.43016149680),
      (0.00001221029, 0.19900650030, 108.46121608020),
      (0.00000946181, 1.19253165736, 127.47179660680),
      (0.00001150989, 4.17898916639, 33.67961751290)
    ]),
    _vsop_series_t([
      (74.78159860910, 0.00000000000, 0.00000000000),
      (0.00154332863, 5.24158770553, 74.78159856730),
      (0.00024456474, 1.71260334156, 1.48447270830),
      (0.00009258442, 0.42829732350, 11.04570026390),
      (0.00008265977, 1.50218091379, 63.73589830340),
      (0.00009150160, 1.41213765216, 149.56319713460)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.01346277648, 2.61877810547, 74.78159856730),
      (0.00062341400, 5.08111189648, 149.56319713460),
      (0.00061601196, 3.14159265359, 0.00000000000),
      (0.00009963722, 1.61603805646, 76.26607127560),
      (0.00009926160, 0.57630380333, 73.29712585900)
    ]),
    _vsop_series_t([
      (0.00034101978, 0.01321929936, 74.78159856730)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (19.21264847206, 0.00000000000, 0.00000000000),
      (0.88784984413, 5.60377527014, 74.78159856730),
      (0.03440836062, 0.32836099706, 73.29712585900),
      (0.02055653860, 1.78295159330, 149.56319713460),
      (0.00649322410, 4.52247285911, 76.26607127560),
      (0.00602247865, 3.86003823674, 63.73589830340),
      (0.00496404167, 1.40139935333, 454.90936652730),
      (0.00338525369, 1.58002770318, 138.51749687070),
      (0.00243509114, 1.57086606044, 71.81265315070),
      (0.00190522303, 1.99809394714, 1.48447270830),
      (0.00161858838, 2.79137786799, 148.07872442630),
      (0.00143706183, 1.38368544947, 11.04570026390),
      (0.00093192405, 0.17437220467, 36.64856292950),
      (0.00071424548, 4.24509236074, 224.34479570190),
      (0.00089806014, 3.66105364565, 109.94568878850),
      (0.00039009723, 1.66971401684, 70.84944530420),
      (0.00046677296, 1.39976401694, 35.16409022120),
      (0.00039025624, 3.36234773834, 277.03499374140),
      (0.00036755274, 3.88649278513, 146.59425171800),
      (0.00030348723, 0.70100838798, 151.04766984290),
      (0.00029156413, 3.18056336700, 77.75054398390),
      (0.00022637073, 0.72518687029, 529.69096509460),
      (0.00011959076, 1.75043392140, 984.60033162190),
      (0.00025620756, 5.25656086672, 380.12776796000)
    ]),
    _vsop_series_t([
      (0.01479896629, 3.67205697578, 74.78159856730)
    ])
  ])
),
_vsop_model_t(    # Neptune
  _vsop_formula_t([
    _vsop_series_t([
      (5.31188633046, 0.00000000000, 0.00000000000),
      (0.01798475530, 2.90101273890, 38.13303563780),
      (0.01019727652, 0.48580922867, 1.48447270830),
      (0.00124531845, 4.83008090676, 36.64856292950),
      (0.00042064466, 5.41054993053, 2.96894541660),
      (0.00037714584, 6.09221808686, 35.16409022120),
      (0.00033784738, 1.24488874087, 76.26607127560),
      (0.00016482741, 0.00007727998, 491.55792945680),
      (0.00009198584, 4.93747051954, 39.61750834610),
      (0.00008994250, 0.27462171806, 175.16605980020)
    ]),
    _vsop_series_t([
      (38.13303563957, 0.00000000000, 0.00000000000),
      (0.00016604172, 4.86323329249, 1.48447270830),
      (0.00015744045, 2.27887427527, 38.13303563780)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (0.03088622933, 1.44104372644, 38.13303563780),
      (0.00027780087, 5.91271884599, 76.26607127560),
      (0.00027623609, 0.00000000000, 0.00000000000),
      (0.00015355489, 2.52123799551, 36.64856292950),
      (0.00015448133, 3.50877079215, 39.61750834610)
    ])
  ]),
  _vsop_formula_t([
    _vsop_series_t([
      (30.07013205828, 0.00000000000, 0.00000000000),
      (0.27062259632, 1.32999459377, 38.13303563780),
      (0.01691764014, 3.25186135653, 36.64856292950),
      (0.00807830553, 5.18592878704, 1.48447270830),
      (0.00537760510, 4.52113935896, 35.16409022120),
      (0.00495725141, 1.57105641650, 491.55792945680),
      (0.00274571975, 1.84552258866, 175.16605980020),
      (0.00012012320, 1.92059384991, 1021.24889455140),
      (0.00121801746, 5.79754470298, 76.26607127560),
      (0.00100896068, 0.37702724930, 73.29712585900),
      (0.00135134092, 3.37220609835, 39.61750834610),
      (0.00007571796, 1.07149207335, 388.46515523820)
    ])
  ])
),
]

def _VsopFormula(formula: _vsop_formula_t, t: float, clamp_angle: bool) -> float:
    tpower = 1.0
    coord = 0.0
    for series in formula.seriesList:
        incr = tpower * sum((ampl * math.cos(phas + freq*t)) for (ampl, phas, freq) in series.termList)
        if clamp_angle:
            # Longitude angles can be hundreds of radians.
            # Improve precision by keeping each increment within [-2*pi, +2*pi].
            incr = math.fmod(incr, _PI2)
        coord += incr
        tpower *= t
    return coord

def _VsopDeriv(formula: _vsop_formula_t, t: float) -> float:
    tpower = 1.0      # t**s
    dpower = 0.0      # t**(s-1)
    deriv = 0.0
    s = 0
    for series in formula.seriesList:
        sin_sum = 0.0
        cos_sum = 0.0
        for (ampl, phas, freq) in series.termList:
            angle = phas + (t * freq)
            sin_sum += ampl * freq * math.sin(angle)
            if s > 0:
                cos_sum += ampl * math.cos(angle)
        deriv += (s * dpower * cos_sum) - (tpower * sin_sum)
        dpower = tpower
        tpower *= t
        s += 1
    return deriv

_DAYS_PER_MILLENNIUM = 365250.0

def _VsopRotate(eclip: _TerseVector) -> _TerseVector:
    # Convert ecliptic cartesian coordinates to equatorial cartesian coordinates.
    x = eclip.x + 0.000000440360*eclip.y - 0.000000190919*eclip.z
    y = -0.000000479966*eclip.x + 0.917482137087*eclip.y - 0.397776982902*eclip.z
    z = 0.397776982902*eclip.y + 0.917482137087*eclip.z
    return _TerseVector(x, y, z)

def _VsopSphereToRect(lon: float, lat: float, rad: float) -> _TerseVector:
    # Convert spherical coordinates to cartesian coordinates.
    r_coslat = rad * math.cos(lat)
    return _TerseVector(
        r_coslat * math.cos(lon),
        r_coslat * math.sin(lon),
        rad * math.sin(lat)
    )

def _CalcVsop(model: _vsop_model_t, time: Time) -> Vector:
    t = time.tt / _DAYS_PER_MILLENNIUM
    lon = _VsopFormula(model.lon, t, True)
    lat = _VsopFormula(model.lat, t, False)
    rad = _VsopFormula(model.rad, t, False)
    eclip = _VsopSphereToRect(lon, lat, rad)
    return _VsopRotate(eclip).ToAstroVector(time)

class _body_state_t:
    def __init__(self, tt: float, r: _TerseVector, v: _TerseVector) -> None:
        self.tt  = tt
        self.r = r
        self.v = v

    def clone(self) -> "_body_state_t":
        '''Make a copy of this body state.'''
        return _body_state_t(self.tt, self.r.clone(), self.v.clone())

    def __sub__(self, other: "_body_state_t") -> "_body_state_t":
        return _body_state_t(self.tt, self.r - other.r, self.v - other.v)

def _CalcVsopPosVel(model: _vsop_model_t, tt: float) -> _body_state_t:
    t = tt / _DAYS_PER_MILLENNIUM

    lon = _VsopFormula(model.lon, t, True)
    lat = _VsopFormula(model.lat, t, False)
    rad = _VsopFormula(model.rad, t, False)

    dlon_dt = _VsopDeriv(model.lon, t)
    dlat_dt = _VsopDeriv(model.lat, t)
    drad_dt = _VsopDeriv(model.rad, t)

    # Use spherical coords and spherical derivatives to calculate
    # the velocity vector in rectangular coordinates.

    coslon = math.cos(lon)
    sinlon = math.sin(lon)
    coslat = math.cos(lat)
    sinlat = math.sin(lat)

    vx = (
        + (drad_dt * coslat * coslon)
        - (rad * sinlat * coslon * dlat_dt)
        - (rad * coslat * sinlon * dlon_dt)
    )

    vy = (
        + (drad_dt * coslat * sinlon)
        - (rad * sinlat * sinlon * dlat_dt)
        + (rad * coslat * coslon * dlon_dt)
    )

    vz = (
        + (drad_dt * sinlat)
        + (rad * coslat * dlat_dt)
    )

    eclip_pos = _VsopSphereToRect(lon, lat, rad)

    # Convert speed units from [AU/millennium] to [AU/day].
    eclip_vel = _TerseVector(vx, vy, vz) / _DAYS_PER_MILLENNIUM

    # Rotate the vectors from ecliptic to equatorial coordinates.
    equ_pos = _VsopRotate(eclip_pos)
    equ_vel = _VsopRotate(eclip_vel)
    return _body_state_t(tt, equ_pos, equ_vel)


def _AdjustBarycenter(ssb: Vector, time: Time, body: Body, pmass: float) -> None:
    shift = pmass / (pmass + _SUN_GM)
    planet = _CalcVsop(_vsop[body.value], time)
    ssb.x += shift * planet.x
    ssb.y += shift * planet.y
    ssb.z += shift * planet.z


def _CalcSolarSystemBarycenter(time: Time) -> Vector:
    ssb = Vector(0.0, 0.0, 0.0, time)
    _AdjustBarycenter(ssb, time, Body.Jupiter, _JUPITER_GM)
    _AdjustBarycenter(ssb, time, Body.Saturn,  _SATURN_GM)
    _AdjustBarycenter(ssb, time, Body.Uranus,  _URANUS_GM)
    _AdjustBarycenter(ssb, time, Body.Neptune, _NEPTUNE_GM)
    return ssb

def _CalcEarth(time: Time) -> Vector:
    return _CalcVsop(_vsop[Body.Earth.value], time)

# END VSOP
#----------------------------------------------------------------------------
# BEGIN Pluto Integrator

class _pstate:
    def __init__(self, tt: float, pos: Tuple[float, float, float], vel: Tuple[float, float, float]) -> None:
        self.tt = tt
        self.pos = _TerseVector(pos[0], pos[1], pos[2])
        self.vel = _TerseVector(vel[0], vel[1], vel[2])

_PLUTO_NUM_STATES = 51
_PLUTO_TIME_STEP  = 29200
_PLUTO_DT         = 146
_PLUTO_NSTEPS     = 201

_PlutoStateTable: List[_pstate] = [
    _pstate( -730000.0, (-26.118207232108, -14.376168177825,   3.384402515299), ( 1.6339372163656e-03, -2.7861699588508e-03, -1.3585880229445e-03))
,   _pstate( -700800.0, ( 41.974905202127,  -0.448502952929, -12.770351505989), ( 7.3458569351457e-04,  2.2785014891658e-03,  4.8619778602049e-04))
,   _pstate( -671600.0, ( 14.706930780744,  44.269110540027,   9.353698474772), (-2.1000147999800e-03,  2.2295915939915e-04,  7.0143443551414e-04))
,   _pstate( -642400.0, (-29.441003929957,  -6.430161530570,   6.858481011305), ( 8.4495803960544e-04, -3.0783914758711e-03, -1.2106305981192e-03))
,   _pstate( -613200.0, ( 39.444396946234,  -6.557989760571, -13.913760296463), ( 1.1480029005873e-03,  2.2400006880665e-03,  3.5168075922288e-04))
,   _pstate( -584000.0, ( 20.230380950700,  43.266966657189,   7.382966091923), (-1.9754081700585e-03,  5.3457141292226e-04,  7.5929169129793e-04))
,   _pstate( -554800.0, (-30.658325364620,   2.093818874552,   9.880531138071), ( 6.1010603013347e-05, -3.1326500935382e-03, -9.9346125151067e-04))
,   _pstate( -525600.0, ( 35.737703251673, -12.587706024764, -14.677847247563), ( 1.5802939375649e-03,  2.1347678412429e-03,  1.9074436384343e-04))
,   _pstate( -496400.0, ( 25.466295188546,  41.367478338417,   5.216476873382), (-1.8054401046468e-03,  8.3283083599510e-04,  8.0260156912107e-04))
,   _pstate( -467200.0, (-29.847174904071,  10.636426313081,  12.297904180106), (-6.3257063052907e-04, -2.9969577578221e-03, -7.4476074151596e-04))
,   _pstate( -438000.0, ( 30.774692107687, -18.236637015304, -14.945535879896), ( 2.0113162005465e-03,  1.9353827024189e-03, -2.0937793168297e-06))
,   _pstate( -408800.0, ( 30.243153324028,  38.656267888503,   2.938501750218), (-1.6052508674468e-03,  1.1183495337525e-03,  8.3333973416824e-04))
,   _pstate( -379600.0, (-27.288984772533,  18.643162147874,  14.023633623329), (-1.1856388898191e-03, -2.7170609282181e-03, -4.9015526126399e-04))
,   _pstate( -350400.0, ( 24.519605196774, -23.245756064727, -14.626862367368), ( 2.4322321483154e-03,  1.6062008146048e-03, -2.3369181613312e-04))
,   _pstate( -321200.0, ( 34.505274805875,  35.125338586954,   0.557361475637), (-1.3824391637782e-03,  1.3833397561817e-03,  8.4823598806262e-04))
,   _pstate( -292000.0, (-23.275363915119,  25.818514298769,  15.055381588598), (-1.6062295460975e-03, -2.3395961498533e-03, -2.4377362639479e-04))
,   _pstate( -262800.0, ( 17.050384798092, -27.180376290126, -13.608963321694), ( 2.8175521080578e-03,  1.1358749093955e-03, -4.9548725258825e-04))
,   _pstate( -233600.0, ( 38.093671910285,  30.880588383337,  -1.843688067413), (-1.1317697153459e-03,  1.6128814698472e-03,  8.4177586176055e-04))
,   _pstate( -204400.0, (-18.197852930878,  31.932869934309,  15.438294826279), (-1.9117272501813e-03, -1.9146495909842e-03, -1.9657304369835e-05))
,   _pstate( -175200.0, (  8.528924039997, -29.618422200048, -11.805400994258), ( 3.1034370787005e-03,  5.1393633292430e-04, -7.7293066202546e-04))
,   _pstate( -146000.0, ( 40.946857258640,  25.904973592021,  -4.256336240499), (-8.3652705194051e-04,  1.8129497136404e-03,  8.1564228273060e-04))
,   _pstate( -116800.0, (-12.326958895325,  36.881883446292,  15.217158258711), (-2.1166103705038e-03, -1.4814420035990e-03,  1.7401209844705e-04))
,   _pstate(  -87600.0, ( -0.633258375909, -30.018759794709,  -9.171932874950), ( 3.2016994581737e-03, -2.5279858672148e-04, -1.0411088271861e-03))
,   _pstate(  -58400.0, ( 42.936048423883,  20.344685584452,  -6.588027007912), (-5.0525450073192e-04,  1.9910074335507e-03,  7.7440196540269e-04))
,   _pstate(  -29200.0, ( -5.975910552974,  40.611809958460,  14.470131723673), (-2.2184202156107e-03, -1.0562361130164e-03,  3.3652250216211e-04))
,   _pstate(       0.0, ( -9.875369580774, -27.978926224737,  -5.753711824704), ( 3.0287533248818e-03, -1.1276087003636e-03, -1.2651326732361e-03))
,   _pstate(   29200.0, ( 43.958831986165,  14.214147973292,  -8.808306227163), (-1.4717608981871e-04,  2.1404187242141e-03,  7.1486567806614e-04))
,   _pstate(   58400.0, (  0.678136763520,  43.094461639362,  13.243238780721), (-2.2358226110718e-03, -6.3233636090933e-04,  4.7664798895648e-04))
,   _pstate(   87600.0, (-18.282602096834, -23.305039586660,  -1.766620508028), ( 2.5567245263557e-03, -1.9902940754171e-03, -1.3943491701082e-03))
,   _pstate(  116800.0, ( 43.873338744526,   7.700705617215, -10.814273666425), ( 2.3174803055677e-04,  2.2402163127924e-03,  6.2988756452032e-04))
,   _pstate(  146000.0, (  7.392949027906,  44.382678951534,  11.629500214854), (-2.1932815453830e-03, -2.1751799585364e-04,  5.9556516201114e-04))
,   _pstate(  175200.0, (-24.981690229261, -16.204012851426,   2.466457544298), ( 1.8193989149580e-03, -2.6765419531201e-03, -1.3848283502247e-03))
,   _pstate(  204400.0, ( 42.530187039511,   0.845935508021, -12.554907527683), ( 6.5059779150669e-04,  2.2725657282262e-03,  5.1133743202822e-04))
,   _pstate(  233600.0, ( 13.999526486822,  44.462363044894,   9.669418486465), (-2.1079296569252e-03,  1.7533423831993e-04,  6.9128485798076e-04))
,   _pstate(  262800.0, (-29.184024803031,  -7.371243995762,   6.493275957928), ( 9.3581363109681e-04, -3.0610357109184e-03, -1.2364201089345e-03))
,   _pstate(  292000.0, ( 39.831980671753,  -6.078405766765, -13.909815358656), ( 1.1117769689167e-03,  2.2362097830152e-03,  3.6230548231153e-04))
,   _pstate(  321200.0, ( 20.294955108476,  43.417190420251,   7.450091985932), (-1.9742157451535e-03,  5.3102050468554e-04,  7.5938408813008e-04))
,   _pstate(  350400.0, (-30.669992302160,   2.318743558955,   9.973480913858), ( 4.5605107450676e-05, -3.1308219926928e-03, -9.9066533301924e-04))
,   _pstate(  379600.0, ( 35.626122155983, -12.897647509224, -14.777586508444), ( 1.6015684949743e-03,  2.1171931182284e-03,  1.8002516202204e-04))
,   _pstate(  408800.0, ( 26.133186148561,  41.232139187599,   5.006401326220), (-1.7857704419579e-03,  8.6046232702817e-04,  8.0614690298954e-04))
,   _pstate(  438000.0, (-29.576740229230,  11.863535943587,  12.631323039872), (-7.2292830060955e-04, -2.9587820140709e-03, -7.0824296450300e-04))
,   _pstate(  467200.0, ( 29.910805787391, -19.159019294000, -15.013363865194), ( 2.0871080437997e-03,  1.8848372554514e-03, -3.8528655083926e-05))
,   _pstate(  496400.0, ( 31.375957451819,  38.050372720763,   2.433138343754), (-1.5546055556611e-03,  1.1699815465629e-03,  8.3565439266001e-04))
,   _pstate(  525600.0, (-26.360071336928,  20.662505904952,  14.414696258958), (-1.3142373118349e-03, -2.6236647854842e-03, -4.2542017598193e-04))
,   _pstate(  554800.0, ( 22.599441488648, -24.508879898306, -14.484045731468), ( 2.5454108304806e-03,  1.4917058755191e-03, -3.0243665086079e-04))
,   _pstate(  584000.0, ( 35.877864013014,  33.894226366071,  -0.224524636277), (-1.2941245730845e-03,  1.4560427668319e-03,  8.4762160640137e-04))
,   _pstate(  613200.0, (-21.538149762417,  28.204068269761,  15.321973799534), (-1.7312117409010e-03, -2.1939631314577e-03, -1.6316913275180e-04))
,   _pstate(  642400.0, ( 13.971521374415, -28.339941764789, -13.083792871886), ( 2.9334630526035e-03,  9.1860931752944e-04, -5.9939422488627e-04))
,   _pstate(  671600.0, ( 39.526942044143,  28.939897360110,  -2.872799527539), (-1.0068481658095e-03,  1.7021132888090e-03,  8.3578230511981e-04))
,   _pstate(  700800.0, (-15.576200701394,  34.399412961275,  15.466033737854), (-2.0098814612884e-03, -1.7191109825989e-03,  7.0414782780416e-05))
,   _pstate(  730000.0, (  4.243252837090, -30.118201690825, -10.707441231349), ( 3.1725847067411e-03,  1.6098461202270e-04, -9.0672150593868e-04))
]


def _AdjustBarycenterPosVel(ssb: _body_state_t, tt: float, body: Body, planet_gm: float) -> _body_state_t:
    shift = planet_gm / (planet_gm + _SUN_GM)
    planet = _CalcVsopPosVel(_vsop[body.value], tt)
    ssb.r += shift * planet.r
    ssb.v += shift * planet.v
    return planet

def _AccelerationIncrement(small_pos: _TerseVector, gm: float, major_pos: _TerseVector) -> _TerseVector:
    delta = major_pos - small_pos
    r2 = delta.quadrature()
    return (gm / (r2 * math.sqrt(r2))) * delta


class _major_bodies_t:
    def __init__(self, tt: float) -> None:
        # Accumulate the Solar System Barycenter position.
        ssb = _body_state_t(tt, _TerseVector(0,0,0), _TerseVector(0,0,0))
        # Calculate the position and velocity vectors of the 4 major planets.
        self.Jupiter = _AdjustBarycenterPosVel(ssb, tt, Body.Jupiter, _JUPITER_GM)
        self.Saturn  = _AdjustBarycenterPosVel(ssb, tt, Body.Saturn,  _SATURN_GM)
        self.Uranus  = _AdjustBarycenterPosVel(ssb, tt, Body.Uranus,  _URANUS_GM)
        self.Neptune = _AdjustBarycenterPosVel(ssb, tt, Body.Neptune, _NEPTUNE_GM)
        # Convert the planets' vectors from heliocentric to barycentric.
        self.Jupiter.r -= ssb.r
        self.Jupiter.v -= ssb.v
        self.Saturn.r  -= ssb.r
        self.Saturn.v  -= ssb.v
        self.Uranus.r  -= ssb.r
        self.Uranus.v  -= ssb.v
        self.Neptune.r -= ssb.r
        self.Neptune.v -= ssb.v
        # Convert heliocentric SSB to barycentric Sun.
        self.Sun = _body_state_t(tt, -1*ssb.r, -1*ssb.v)

    def Acceleration(self, pos: _TerseVector) -> _TerseVector:
        '''Use barycentric coordinates of the Sun and major planets to calculate
        the gravitational acceleration vector experienced at location 'pos'.'''
        acc  = _AccelerationIncrement(pos, _SUN_GM,     self.Sun.r)
        acc += _AccelerationIncrement(pos, _JUPITER_GM, self.Jupiter.r)
        acc += _AccelerationIncrement(pos, _SATURN_GM,  self.Saturn.r)
        acc += _AccelerationIncrement(pos, _URANUS_GM,  self.Uranus.r)
        acc += _AccelerationIncrement(pos, _NEPTUNE_GM, self.Neptune.r)
        return acc


class _body_grav_calc_t:
    def __init__(self, tt: float, r: _TerseVector, v: _TerseVector, a: _TerseVector) -> None:
        self.tt = tt    # J2000 terrestrial time [days]
        self.r = r      # position [au]
        self.v = v      # velocity [au/day]
        self.a = a      # acceleration [au/day^2]

    def clone(self) -> "_body_grav_calc_t":
        '''Creates a copy of this gravity simulation state.'''
        return _body_grav_calc_t(self.tt, self.r.clone(), self.v.clone(), self.a.clone())


class _grav_sim_t:
    def __init__(self, bary: _major_bodies_t, grav: _body_grav_calc_t) -> None:
        self.bary = bary
        self.grav = grav


def _UpdatePosition(dt: float, r: _TerseVector, v: _TerseVector, a: _TerseVector) -> _TerseVector:
    return _TerseVector(
        r.x + dt*(v.x + dt*a.x/2.0),
        r.y + dt*(v.y + dt*a.y/2.0),
        r.z + dt*(v.z + dt*a.z/2.0)
    )

def _UpdateVelocity(dt: float, v: _TerseVector, a: _TerseVector) -> _TerseVector:
    return _TerseVector(
        v.x + dt*a.x,
        v.y + dt*a.y,
        v.z + dt*a.z
    )


def _GravSim(tt2: float, calc1: _body_grav_calc_t) -> _grav_sim_t:
    dt = tt2 - calc1.tt

    # Calculate where the major bodies (Sun, Jupiter...Neptune) will be at tt2.
    bary2 = _major_bodies_t(tt2)

    # Estimate position of small body as if current acceleration applies across the whole time interval.
    approx_pos = _UpdatePosition(dt, calc1.r, calc1.v, calc1.a)

    # Calculate the average acceleration of the endpoints.
    # This becomes our estimate of the mean effective acceleration over the whole interval.
    mean_acc = bary2.Acceleration(approx_pos).mean(calc1.a)

    # Refine the estimates of [pos, vel, acc] at tt2 using the mean acceleration.
    pos = _UpdatePosition(dt, calc1.r, calc1.v, mean_acc)
    vel = calc1.v + dt*mean_acc
    acc = bary2.Acceleration(pos)
    grav = _body_grav_calc_t(tt2, pos, vel, acc)
    return _grav_sim_t(bary2, grav)


_pluto_cache: List[Optional[List[_body_grav_calc_t]]] = [None] * (_PLUTO_NUM_STATES - 1)


def _ClampIndex(frac: float, nsteps: int) -> int:
    index = math.floor(frac)
    if index < 0:
        return 0
    if index >= nsteps:
        return nsteps-1
    return index


def _GravFromState(entry: _pstate) -> _grav_sim_t:
    bary = _major_bodies_t(entry.tt)
    r = entry.pos + bary.Sun.r
    v = entry.vel + bary.Sun.v
    a = bary.Acceleration(r)
    grav = _body_grav_calc_t(entry.tt, r, v, a)
    return _grav_sim_t(bary, grav)


def _GetSegment(cache: List[Optional[List[_body_grav_calc_t]]], tt: float) -> Optional[List[_body_grav_calc_t]]:
    if (tt < _PlutoStateTable[0].tt) or (tt > _PlutoStateTable[_PLUTO_NUM_STATES-1].tt):
        # Don't bother calculating a segment. Let the caller crawl backward/forward to this time.
        return None

    seg_index = _ClampIndex((tt - _PlutoStateTable[0].tt) / _PLUTO_TIME_STEP, _PLUTO_NUM_STATES-1)
    if cache[seg_index] is None:
        seg = cache[seg_index] = [ _GravFromState(_PlutoStateTable[seg_index]).grav ]

        # Simulate forwards from the lower time bound.
        step_tt = seg[0].tt
        i = 1
        while i < _PLUTO_NSTEPS-1:
            step_tt += _PLUTO_DT
            seg.append(_GravSim(step_tt, seg[i-1]).grav)
            i += 1
        seg.append(_GravFromState(_PlutoStateTable[seg_index + 1]).grav)

        # Simulate backwards from the upper time bound.
        # Tricky: the reverse list will be one element shorter than `seg`,
        # because we don't need to fade-mix the first time slot in reverse.
        step_tt = seg[_PLUTO_NSTEPS-1].tt
        reverse = [ seg[-1] ]
        i = _PLUTO_NSTEPS - 2
        while i > 0:
            step_tt -= _PLUTO_DT
            reverse.append(_GravSim(step_tt, reverse[-1]).grav)
            i -= 1
        reverse.reverse()

        # Fade-mix the two series so that there are no discontinuities.
        i = _PLUTO_NSTEPS - 2
        while i > 0:
            ramp = i / (_PLUTO_NSTEPS-1)
            seg[i].r = seg[i].r*(1 - ramp) + reverse[i-1].r*ramp
            seg[i].v = seg[i].v*(1 - ramp) + reverse[i-1].v*ramp
            seg[i].a = seg[i].a*(1 - ramp) + reverse[i-1].a*ramp
            i -= 1

    return cache[seg_index]


def _CalcPlutoOneWay(entry: _pstate, target_tt: float, dt: float) -> _grav_sim_t:
    sim = _GravFromState(entry)
    n = math.ceil((target_tt - sim.grav.tt) / dt)
    for i in range(n):
        sim = _GravSim(target_tt if (i+1 == n) else (sim.grav.tt + dt), sim.grav)
    return sim


def _CalcPluto(time: Time, helio: bool) -> StateVector:
    bary = None
    seg = _GetSegment(_pluto_cache, time.tt)
    if seg is None:
        # The target time is outside the year range 0000..4000.
        # Calculate it by crawling backward from 0000 or forward from 4000.
        # FIXFIXFIX - This is super slow. Could optimize this with extra caching if needed.
        if time.tt < _PlutoStateTable[0].tt:
            sim = _CalcPlutoOneWay(_PlutoStateTable[0], time.tt, -_PLUTO_DT)
        else:
            sim = _CalcPlutoOneWay(_PlutoStateTable[_PLUTO_NUM_STATES-1], time.tt, +_PLUTO_DT)
        r = sim.grav.r
        v = sim.grav.v
        bary = sim.bary
    else:
        left = _ClampIndex((time.tt - seg[0].tt) / _PLUTO_DT, _PLUTO_NSTEPS-1)
        s1 = seg[left]
        s2 = seg[left+1]

        # Find mean acceleration vector over the interval.
        acc = s1.a.mean(s2.a)

        # Use Newtonian mechanics to extrapolate away from t1 in the positive time direction.
        ra = _UpdatePosition(time.tt - s1.tt, s1.r, s1.v, acc)
        va = _UpdateVelocity(time.tt - s1.tt, s1.v, acc)

        # Use Newtonian mechanics to extrapolate away from t2 in the negative time direction.
        rb = _UpdatePosition(time.tt - s2.tt, s2.r, s2.v, acc)
        vb = _UpdateVelocity(time.tt - s2.tt, s2.v, acc)

        # Use fade in/out idea to blend the two position estimates.
        ramp = (time.tt - s1.tt)/_PLUTO_DT
        r = ra*(1 - ramp) + rb*ramp
        v = va*(1 - ramp) + vb*ramp

    if helio:
        # Convert barycentric vectors to heliocentric vectors.
        if bary is None:
            bary = _major_bodies_t(time.tt)
        r -= bary.Sun.r
        v -= bary.Sun.v

    return StateVector(r.x, r.y, r.z, v.x, v.y, v.z, time)

# END Jupiter Moons
#----------------------------------------------------------------------------
# BEGIN Search

def _QuadInterp(tm: float, dt: float, fa: float, fm: float, fb: float) -> Optional[Tuple[float, float]]:
    Q = (fb + fa)/2 - fm
    R = (fb - fa)/2
    S = fm

    if Q == 0.0:
        # This is a line, not a parabola.
        if R == 0.0:
            # This is a HORIZONTAL line... can't make progress!
            return None
        x = -S / R
        if not (-1.0 <= x <= +1.0):
            return None  # out of bounds
    else:
        # It really is a parabola. Find roots x1, x2.
        u = R*R - 4*Q*S
        if u <= 0.0:
            return None
        ru = math.sqrt(u)
        x1 = (-R + ru) / (2.0 * Q)
        x2 = (-R - ru) / (2.0 * Q)

        if -1.0 <= x1 <= +1.0:
            if -1.0 <= x2 <= +1.0:
                # Two solutions... so parabola intersects twice.
                return None
            x = x1
        elif -1 <= x2 <= +1:
            x = x2
        else:
            return None

    t = tm + x*dt
    df_dt = (2*Q*x + R) / dt
    return (t, df_dt)

def Search(func: Callable[[Any, Time], float], context: object, t1: Time, t2: Time, dt_tolerance_seconds: float) -> Optional[Time]:
    """Searches for a time at which a function's value increases through zero.

    Certain astronomy calculations involve finding a time when an event occurs.
    Often such events can be defined as the root of a function:
    the time at which the function's value becomes zero.

    `Search` finds the *ascending root* of a function: the time at which
    the function's value becomes zero while having a positive slope. That is, as time increases,
    the function transitions from a negative value, through zero at a specific moment,
    to a positive value later. The goal of the search is to find that specific moment.

    The search function is specified by two parameters: `func` and `context`.
    The `func` parameter is a function itself that accepts a time
    and a context containing any other arguments needed to evaluate the function.
    The `context` parameter supplies that context for the given search.
    As an example, a caller may wish to find the moment a celestial body reaches a certain
    ecliptic longitude. In that case, the caller might create a type (class, tuple, whatever)
    that contains a #Body member to specify the body and a numeric value to hold the target longitude.
    A different function might use a completely different context type.

    Every time it is called, `func` returns a `float` value or it raises an exception.
    If `func` raises an exception, the search immediately fails and the exception is
    propagated back to the caller.
    Otherwise, the search proceeds until it either finds the ascending root or fails for some reason.

    The search calls `func` repeatedly to rapidly narrow in on any ascending
    root within the time window specified by `t1` and `t2`. The search never
    reports a solution outside this time window.

    `Search` uses a combination of bisection and quadratic interpolation
    to minimize the number of function calls. However, it is critical that the
    supplied time window be small enough that there cannot be more than one root
    (ascedning or descending) within it; otherwise the search can fail.
    Beyond that, it helps to make the time window as small as possible, ideally
    such that the function itself resembles a smooth parabolic curve within that window.

    If an ascending root is not found, or more than one root
    (ascending and/or descending) exists within the window `t1`..`t2`,
    `Search` will return `None` to indicate a normal search failure.

    If the search does not converge within 20 iterations, it will raise
    an #Error exception.

    Parameters
    ----------
    func : function(context, Time)
        A function that takes an arbitrary context parameter and a #Time parameter.
        Returns a float value.  See remarks above for more details.
    context : object
        An arbitrary data structure needed to be passed to the function `func`
        every time it is called.
    t1 : float
        The lower time bound of the search window.
        See remarks above for more details.
    t2 : float
        The upper time bound of the search window.
        See remarks above for more details.
    dt_tolerance_seconds : float
        Specifies an amount of time in seconds within which a bounded ascending root
        is considered accurate enough to stop. A typical value is 1 second.

    Returns
    -------
    Time or `None`
        If the search is successful, returns a #Time object that is within
        `dt_tolerance_seconds` of an ascending root.
        In this case, the returned time value will always be within the
        inclusive range [`t1`, `t2`].
        If there is no ascending root, or there is more than one ascending root,
        the function returns `None`.

    """
    dt_days = abs(dt_tolerance_seconds / _SECONDS_PER_DAY)
    f1 = func(context, t1)
    f2 = func(context, t2)
    iter_count = 0
    iter_limit = 20
    calc_fmid = True
    while True:
        iter_count += 1
        if iter_count > iter_limit:
            raise Error('Excessive iteration in Search')

        dt = (t2.tt - t1.tt) / 2.0
        tmid = t1.AddDays(dt)
        if abs(dt) < dt_days:
            # We are close enough to the event to stop the search.
            return tmid

        if calc_fmid:
            fmid = func(context, tmid)
        else:
            # We already have the correct value of fmid from the previous loop.
            calc_fmid = True

        # Quadratic interpolation:
        # Try to find a parabola that passes through the 3 points we have sampled:
        # (t1,f1), (tmid,fmid), (t2,f2).
        q = _QuadInterp(tmid.ut, t2.ut - tmid.ut, f1, fmid, f2)
        if q:
            (q_ut, q_df_dt) = q
            tq = Time(q_ut)
            fq = func(context, tq)
            if q_df_dt != 0.0:
                dt_guess = abs(fq / q_df_dt)
                if dt_guess < dt_days:
                    # The estimated time error is small enough that we can quit now.
                    return tq

                # Try guessing a tighter boundary with the interpolated root at the center.
                dt_guess *= 1.2
                if dt_guess < dt / 10.0:
                    tleft = tq.AddDays(-dt_guess)
                    tright = tq.AddDays(+dt_guess)
                    if (tleft.ut - t1.ut)*(tleft.ut - t2.ut) < 0.0:
                        if (tright.ut - t1.ut)*(tright.ut - t2.ut) < 0.0:
                            fleft = func(context, tleft)
                            fright = func(context, tright)
                            if fleft < 0.0 and fright >= 0.0:
                                f1 = fleft
                                f2 = fright
                                t1 = tleft
                                t2 = tright
                                fmid = fq
                                calc_fmid = False
                                continue

        # Quadratic interpolation attempt did not work out.
        # Just divide the region in two parts and pick whichever one appears to contain a root.
        if f1 < 0.0 and fmid >= 0.0:
            t2 = tmid
            f2 = fmid
            continue

        if fmid < 0.0 and f2 >= 0.0:
            t1 = tmid
            f1 = fmid
            continue

        # Either there is no ascending zero-crossing in this range
        # or the search window is too wide (more than one zero-crossing).
        return None

# END Search
#----------------------------------------------------------------------------


def HelioVector(body: Body, time: Time) -> Vector:
    """Calculates heliocentric Cartesian coordinates of a body in the J2000 equatorial system.

    This function calculates the position of the given celestial body as a vector,
    using the center of the Sun as the origin.  The result is expressed as a Cartesian
    vector in the J2000 equatorial system: the coordinates are based on the mean equator
    of the Earth at noon UTC on 1 January 2000.

    The position is not corrected for light travel time or aberration.
    This is different from the behavior of #GeoVector.

    If given an invalid value for `body`, this function raises an exception.

    Parameters
    ----------
    body : Body
        The celestial body whose heliocentric position is to be calculated:
        The Sun, Moon, EMB, SSB, or any of the planets.
        Also allowed to be a user-defined star created by #DefineStar.
    time : Time
        The time at which to calculate the heliocentric position.

    Returns
    -------
    Vector
        A heliocentric position vector of the center of the given body
        at the given time.
    """
    if body == Body.Pluto:
        planet = _CalcPluto(time, True)
        return Vector(planet.x, planet.y, planet.z, time)

    if 0 <= body.value < len(_vsop):
        return _CalcVsop(_vsop[body.value], time)

    if body == Body.Sun:
        return Vector(0.0, 0.0, 0.0, time)

    if body == Body.Moon:
        e = _CalcEarth(time)
        m = GeoMoon(time)
        return Vector(e.x+m.x, e.y+m.y, e.z+m.z, time)

    if body == Body.EMB:
        e = _CalcEarth(time)
        m = GeoMoon(time)
        d = 1.0 + _EARTH_MOON_MASS_RATIO
        return Vector(e.x+(m.x/d), e.y+(m.y/d), e.z+(m.z/d), time)

    if body == Body.SSB:
        return _CalcSolarSystemBarycenter(time)

    star = _UserDefinedStar(body)
    if star:
        return VectorFromSphere(Spherical(star.dec, 15.0*star.ra, star.dist), time)

    raise InvalidBodyError(body)


class PositionFunction(abc.ABC):
    """A function for which to solve a light-travel time problem.

    This abstract class defines the contract for wrapping a
    position vector as a function of time. A class derived from
    `PositionFunction` must define a `Position` method that
    returns a position vector for a given time.

    The function #CorrectLightTravel solves a generalized
    problem of deducing how far in the past light must have
    left a target object to be seen by an observer at a
    specified time. It is passed an instance of `PositionFunction`
    that expresses a relative position vector function.
    """
    def __init__(self) -> None:
        pass

    @abc.abstractmethod
    def Position(self, time: Time) -> Vector:
        """Returns a relative position vector for a given time.

        Parameters
        ----------
        time : Time
            The time at which to evaluate a relative position vector.

        Returns
        -------
        Vector
        """

def CorrectLightTravel(func: PositionFunction, time: Time) -> Vector:
    """Solve for light travel time of a vector function.

    When observing a distant object, for example Jupiter as seen from Earth,
    the amount of time it takes for light to travel from the object to the
    observer can significantly affect the object's apparent position.
    This function is a generic solver that figures out how long in the
    past light must have left the observed object to reach the observer
    at the specified observation time. It uses #PositionFunction
    to express an arbitrary position vector as a function of time.

    This function repeatedly calls `func.Position`, passing a series of time
    estimates in the past. Then `func.Position` must return a relative state vector between
    the observer and the target. `CorrectLightTravel` keeps calling
    `func.Position` with more and more refined estimates of the time light must have
    left the target to arrive at the observer.

    For common use cases, it is simpler to use #BackdatePosition
    for calculating the light travel time correction of one body observing another body.

    For geocentric calculations, #GeoVector also backdates the returned
    position vector for light travel time, only it returns the observation time in
    the returned vector's `t` field rather than the backdated time.

    Parameters
    ----------
    func : PositionFunction
         An arbitrary position vector as a function of time.

    time : Time
        The observation time for which to solve for light travel delay.

    Returns
    -------
    Vector
        The position vector at the solved backdated time.
        The `t` field holds the time that light left the observed
        body to arrive at the observer at the observation time.
    """
    ltime = time
    for _ in range(10):
        pos = func.Position(ltime)
        ltime2 = time.AddDays(-pos.Length() / C_AUDAY)
        dt = abs(ltime2.tt - ltime.tt)
        if dt < 1.0e-9:     # 86.4 microseconds
            return pos
        ltime = ltime2
    raise NoConvergeError()


class _BodyPosition(PositionFunction):
    def __init__(self, observerBody: Body, targetBody: Body, aberration: bool, observerPos: Optional[Vector]) -> None:
        super().__init__()
        self.observerBody = observerBody
        self.targetBody = targetBody
        self.aberration = aberration
        self.observerPos = observerPos

    def Position(self, time: Time) -> Vector:
        if self.aberration:
            # The following discussion is worded with the observer body being the Earth,
            # which is often the case. However, the same reasoning applies to any observer body
            # without loss of generality.
            #
            # To include aberration, make a good first-order approximation
            # by backdating the Earth's position also.
            # This is confusing, but it works for objects within the Solar System
            # because the distance the Earth moves in that small amount of light
            # travel time (a few minutes to a few hours) is well approximated
            # by a line segment that substends the angle seen from the remote
            # body viewing Earth. That angle is pretty close to the aberration
            # angle of the moving Earth viewing the remote body.
            # In other words, both of the following approximate the aberration angle:
            #     (transverse distance Earth moves) / (distance to body)
            #     (transverse speed of Earth) / (speed of light).
            observerPos = HelioVector(self.observerBody, time)
        else:
            # No aberration, so use the pre-calculated initial position of
            # the observer body that is already stored in this object.
            assert self.observerPos is not None
            observerPos = self.observerPos
        # Subtract the bodies' heliocentric positions to obtain a relative position vector.
        return HelioVector(self.targetBody, time) - observerPos


def BackdatePosition(time: Time, observerBody: Body, targetBody: Body, aberration: bool) -> Vector:
    """Solve for light travel time correction of apparent position.

    When observing a distant object, for example Jupiter as seen from Earth,
    the amount of time it takes for light to travel from the object to the
    observer can significantly affect the object's apparent position.

    This function solves the light travel time correction for the apparent
    relative position vector of a target body as seen by an observer body
    at a given observation time.

    For geocentric calculations, #GeoVector also includes light
    travel time correction, but the time `t` embedded in its returned vector
    refers to the observation time, not the backdated time that light left
    the observed body. Thus `BackdatePosition` provides direct
    access to the light departure time for callers that need it.

    For a more generalized light travel correction solver, see #CorrectLightTravel.

    Parameters
    ----------
    time : Time
        The time of observation.
    observerBody : Body
        The body to be used as the observation location.
    targetBody : Body
        The body to be observed.
    aberration : bool
        `True` to correct for aberration, or `False` to leave uncorrected.

    Returns
    -------
    Vector
        The position vector at the solved backdated time.
        Its `t` field holds the time that light left the observed
        body to arrive at the observer at the observation time.
    """
    if _UserDefinedStar(targetBody):
        # This is a user-defined star, which must be treated as a special case.
        # First, we assume its heliocentric position does not change with time.
        # Second, we assume its heliocentric position has already been corrected
        # for light-travel time, its coordinates given as it appears on Earth at the present.
        # Therefore, no backdating is applied.
        tvec = HelioVector(targetBody, time)
        if aberration:
            # (Observer velocity) - (light vector) = (Aberration-corrected direction to target body).
            # Note that this is an approximation, because technically the light vector should
            # be measured in barycentric coordinates, not heliocentric. The error is very small.
            ostate = HelioState(observerBody, time)
            rvec = tvec - ostate.Position()
            s = C_AUDAY / rvec.Length()    # conversion factor from relative distance to speed of light
            return rvec + ostate.Velocity()/s
        # No correction is needed. Simply return the star's current position as seen from the observer.
        return tvec - HelioVector(observerBody, time)

    if aberration:
        # With aberration, `BackdatePosition` will calculate `observerPos` at different times.
        # Therefore, do not waste time calculating it now.
        # Provide a placeholder value.
        observerPos = None
    else:
        # Without aberration, we need the observer body position at the observation time only.
        # For efficiency, calculate it once and hold onto it, so `BodyPosition` can keep using it.
        observerPos = HelioVector(observerBody, time)
    func = _BodyPosition(observerBody, targetBody, aberration, observerPos)
    return CorrectLightTravel(func, time)


def GeoVector(body: Body, time: Time, aberration: bool) -> Vector:
    """Calculates geocentric Cartesian coordinates of a body in the J2000 equatorial system.

    This function calculates the position of the given celestial body as a vector,
    using the center of the Earth as the origin.  The result is expressed as a Cartesian
    vector in the J2000 equatorial system: the coordinates are based on the mean equator
    of the Earth at noon UTC on 1 January 2000.

    If given an invalid value for `body`, this function will raise an exception.

    Unlike #HelioVector, this function corrects for light travel time.
    This means the position of the body is "back-dated" by the amount of time it takes
    light to travel from that body to an observer on the Earth.

    Also, the position can optionally be corrected for
    [aberration](https://en.wikipedia.org/wiki/Aberration_of_light), an effect
    causing the apparent direction of the body to be shifted due to transverse
    movement of the Earth with respect to the rays of light coming from that body.

    Parameters
    ----------
    body : Body
        A body for which to calculate a heliocentric position: the Sun, Moon, or any of the planets.
    time : Time
        The date and time for which to calculate the position.
    aberration : bool
        A boolean value indicating whether to correct for aberration.

    Returns
    -------
    Vector
        A geocentric position vector of the center of the given body.
    """
    if body == Body.Moon:
        return GeoMoon(time)

    if body == Body.Earth:
        return Vector(0.0, 0.0, 0.0, time)

    # Correct for light-travel time, to get position of body as seen from Earth's center.
    vec = BackdatePosition(time, Body.Earth, body, aberration)

    # Tricky: return the observation time, not the backdated time.
    vec.t = time
    return vec


def _ExportState(terse: _body_state_t, time: Time) -> StateVector:
    return StateVector(
        terse.r.x, terse.r.y, terse.r.z,
        terse.v.x, terse.v.y, terse.v.z,
        time
    )


def HelioState(body: Body, time: Time) -> StateVector:
    """Calculates heliocentric position and velocity vectors for the given body.

    Given a body and a time, calculates the position and velocity
    vectors for the center of that body at that time, relative to the center of the Sun.
    The vectors are expressed in J2000 mean equator coordinates (EQJ).
    If you need the position vector only, it is more efficient to call #HelioVector.
    The Sun's center is a non-inertial frame of reference. In other words, the Sun
    experiences acceleration due to gravitational forces, mostly from the larger
    planets (Jupiter, Saturn, Uranus, and Neptune). If you want to calculate momentum,
    kinetic energy, or other quantities that require a non-accelerating frame
    of reference, consider using #BaryState instead.

    Parameters
    ----------
    body : Body
        The celestial body whose heliocentric state vector is to be calculated.
        Supported values are `Body.Sun`, `Body.SSB`, `Body.Moon`, `Body.EMB`, and all planets:
        `Body.Mercury`, `Body.Venus`, `Body.Earth`, `Body.Mars`, `Body.Jupiter`,
        `Body.Saturn`, `Body.Uranus`, `Body.Neptune`, `Body.Pluto`.
        Also allowed to be a user-defined star created by #DefineStar.
    time : Time
        The date and time for which to calculate position and velocity.

    Returns
    -------
    StateVector
        An object that contains heliocentric position and velocity vectors.
    """
    if body == Body.Sun:
        # Trivial case: the Sun is the origin of the heliocentric frame.
        return StateVector(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, time)

    if body == Body.SSB:
        # Calculate the barycentric Sun. Then the negative of that is the heliocentric SSB.
        bary = _major_bodies_t(time.tt)
        return StateVector(
            -bary.Sun.r.x,
            -bary.Sun.r.y,
            -bary.Sun.r.z,
            -bary.Sun.v.x,
            -bary.Sun.v.y,
            -bary.Sun.v.z,
            time
        )

    if 0 <= body.value < len(_vsop):
        # Planets included in the VSOP87 model.
        planet = _CalcVsopPosVel(_vsop[body.value], time.tt)
        return _ExportState(planet, time)

    if body == Body.Pluto:
        return _CalcPluto(time, True)

    if body in [Body.Moon, Body.EMB]:
        earth = _CalcVsopPosVel(_vsop[Body.Earth.value], time.tt)
        state = GeoMoonState(time) if body == Body.Moon else GeoEmbState(time)
        return StateVector(
            state.x  + earth.r.x,
            state.y  + earth.r.y,
            state.z  + earth.r.z,
            state.vx + earth.v.x,
            state.vy + earth.v.y,
            state.vz + earth.v.z,
            time
        )

    if _UserDefinedStar(body):
        vec = HelioVector(body, time)
        return StateVector(vec.x, vec.y, vec.z, 0.0, 0.0, 0.0, time)

    raise InvalidBodyError(body)


def Equator(body: Body, time: Time, observer: Observer, ofdate: bool, aberration: bool) -> Equatorial:
    """Calculates equatorial coordinates of a celestial body as seen by an observer on the Earth's surface.

    Calculates topocentric equatorial coordinates in one of two different systems:
    J2000 or true-equator-of-date, depending on the value of the `ofdate` parameter.
    Equatorial coordinates include right ascension, declination, and distance in astronomical units.

    This function corrects for light travel time: it adjusts the apparent location
    of the observed body based on how long it takes for light to travel from the body to the Earth.

    This function corrects for *topocentric parallax*, meaning that it adjusts for the
    angular shift depending on where the observer is located on the Earth. This is most
    significant for the Moon, because it is so close to the Earth. However, parallax corection
    has a small effect on the apparent positions of other bodies.

    Correction for aberration is optional, using the `aberration` parameter.

    Parameters
    ----------
    body : Body
        The celestial body to be observed. Not allowed to be `Body.Earth`.
    time : Time
        The date and time at which the observation takes place.
    observer : Observer
        A location on or near the surface of the Earth.
    ofdate : bool
        Selects the date of the Earth's equator in which to express the equatorial coordinates.
        If `True`, returns coordinates using the equator and equinox of date.
        If `False`, returns coordinates converted to the J2000 system.
    aberration : bool
        If `True`, corrects for aberration of light based on the motion of the Earth
        with respect to the heliocentric origin.
        If `False`, does not correct for aberration.

    Returns
    -------
    Equatorial
        Equatorial coordinates in the specified frame of reference.
    """
    gc_observer = _geo_pos(time, observer)
    gc = GeoVector(body, time, aberration)
    j2000 = [
        gc.x - gc_observer[0],
        gc.y - gc_observer[1],
        gc.z - gc_observer[2]
    ]
    if not ofdate:
        return _vector2radec(j2000, time)
    temp = _precession(j2000, time, _PrecessDir.From2000)
    datevect = _nutation(temp, time, _PrecessDir.From2000)
    return _vector2radec(datevect, time)

@enum.unique
class Refraction(enum.Enum):
    """Selects if/how to correct for atmospheric refraction.

    Some functions allow enabling or disabling atmospheric refraction
    for the calculated apparent position of a celestial body
    as seen by an observer on the surface of the Earth.

    Values
    ------
    Airless:      No atmospheric refraction correction.
    Normal:       Recommended correction for standard atmospheric refraction.
    JplHorizons:  Used only for compatibility testing with JPL Horizons online tool.
    """
    Airless = 0
    Normal = 1
    JplHorizons = 2

class HorizontalCoordinates:
    """Coordinates of a celestial body as seen by a topocentric observer.

    Contains horizontal and equatorial coordinates as seen by an observer
    on or near the surface of the Earth (a topocentric observer).
    All coordinates are optionally corrected for atmospheric refraction.

    Attributes
    ----------
    azimuth : float
        The compass direction laterally around the observer's horizon,
        measured in degrees.
        North is 0 degrees, east is 90 degrees, south is 180 degrees, etc.
    altitude : float
        The angle in degrees above (positive) or below (negative) the observer's horizon.
    ra : float
        The right ascension in sidereal hours.
    dec : float
        The declination in degrees.
    """
    def __init__(self, azimuth: float, altitude: float, ra: float, dec: float) -> None:
        self.azimuth = azimuth
        self.altitude = altitude
        self.ra = ra
        self.dec = dec

    def __repr__(self) -> str:
        return 'HorizontalCoordinates(azimuth={}, altitude={}, ra={}, dec={})'.format(
            self.azimuth,
            self.altitude,
            self.ra,
            self.dec
        )

def Horizon(time: Time, observer: Observer, ra: float, dec: float, refraction: Refraction) -> HorizontalCoordinates:
    """Calculates the apparent location of a body relative to the local horizon of an observer on the Earth.

    Given a date and time, the geographic location of an observer on the Earth, and
    equatorial coordinates (right ascension and declination) of a celestial body,
    this function returns horizontal coordinates (azimuth and altitude angles) for the body
    relative to the horizon at the geographic location.

    The right ascension `ra` and declination `dec` passed in must be *equator of date*
    coordinates, based on the Earth's true equator at the date and time of the observation.
    Otherwise the resulting horizontal coordinates will be inaccurate.
    Equator of date coordinates can be obtained by calling #Equator, passing in
    `True` as its `ofdate` parameter. It is also recommended to enable
    aberration correction by passing in `True` for the `aberration` parameter.

    This function optionally corrects for atmospheric refraction.
    For most uses, it is recommended to pass `Refraction.Normal` in the `refraction` parameter to
    correct for optical lensing of the Earth's atmosphere that causes objects
    to appear somewhat higher above the horizon than they actually are.
    However, callers may choose to avoid this correction by passing in `Refraction.Airless`.
    If refraction correction is enabled, the azimuth, altitude, right ascension, and declination
    in the #HorizontalCoordinates object returned by this function will all be corrected for refraction.
    If refraction is disabled, none of these four coordinates will be corrected; in that case,
    the right ascension and declination in the returned object will be numerically identical
    to the respective `ra` and `dec` values passed in.

    Parameters
    ----------
    time : Time
        The date and time for which to find horizontal coordinates.
    observer : Observer
        The location of the observer for which to find horizontal coordinates.
    ra : float
        Right ascension in sidereal hours of the celestial object,
        referred to the mean equinox of date for the J2000 epoch.
    dec : float
        Declination in degrees of the celestial object,
        referred to the mean equator of date for the J2000 epoch.
        Positive values are north of the celestial equator
        and negative values are south of it.
    refraction : Refraction
        The option for selecting whether to correct for atmospheric lensing.
        If `Refraction.Normal`, a well-behaved refraction model is used.
        If `Refraction.Airless`, no refraction correct is performed.
        `Refraction.JplHorizons` is used only for compatibility testing
        with the JPL Horizons online tool.

    Returns
    -------
    HorizontalCoordinates
        The horizontal coordinates (altitude and azimuth), along with
        equatorial coordinates (right ascension and declination), all
        optionally corrected for atmospheric refraction. See remarks above
        for more details.
    """
    if not (Refraction.Airless.value <= refraction.value <= Refraction.JplHorizons.value):
        raise Error('Invalid refraction type')

    latrad = math.radians(observer.latitude)
    lonrad = math.radians(observer.longitude)
    decrad = math.radians(dec)
    rarad = ra * _HOUR2RAD

    sinlat = math.sin(latrad)
    coslat = math.cos(latrad)
    sinlon = math.sin(lonrad)
    coslon = math.cos(lonrad)
    sindc = math.sin(decrad)
    cosdc = math.cos(decrad)
    sinra = math.sin(rarad)
    cosra = math.cos(rarad)

    # Calculate three mutually perpendicular unit vectors
    # in equatorial coordinates: uze, une, uwe.
    #
    # uze = The direction of the observer's local zenith (straight up).
    # une = The direction toward due north on the observer's horizon.
    # uwe = The direction toward due west on the observer's horizon.
    #
    # HOWEVER, these are uncorrected for the Earth's rotation due to the time of day.
    #
    # The components of these 3 vectors are as follows:
    # [0] = x = direction from center of Earth toward 0 degrees longitude (the prime meridian) on equator.
    # [1] = y = direction from center of Earth toward 90 degrees west longitude on equator.
    # [2] = z = direction from center of Earth toward the north pole.

    uze = [coslat*coslon, coslat*sinlon, sinlat]
    une = [-sinlat*coslon, -sinlat*sinlon, coslat]
    uwe = [sinlon, -coslon, 0.0]

    # Correct the vectors uze, une, uwe for the Earth's rotation by calculating
    # sidereal time. Call spin() for each uncorrected vector to rotate about
    # the Earth's axis to yield corrected unit vectors uz, un, uw.
    # Multiply sidereal hours by -15 to convert to degrees and flip eastward
    # rotation of the Earth to westward apparent movement of objects with time.

    angle = -15.0 * SiderealTime(time)
    uz = _spin(angle, uze)
    un = _spin(angle, une)
    uw = _spin(angle, uwe)

    # Convert angular equatorial coordinates (RA, DEC) to
    # cartesian equatorial coordinates in 'p', using the
    # same orientation system as uze, une, uwe.

    p = [cosdc*cosra, cosdc*sinra, sindc]

    # Use dot products of p with the zenith, north, and west
    # vectors to obtain the cartesian coordinates of the body in
    # the observer's horizontal orientation system.
    #
    # pz = zenith component [-1, +1]
    # pn = north  component [-1, +1]
    # pw = west   component [-1, +1]

    pz = p[0]*uz[0] + p[1]*uz[1] + p[2]*uz[2]
    pn = p[0]*un[0] + p[1]*un[1] + p[2]*un[2]
    pw = p[0]*uw[0] + p[1]*uw[1] + p[2]*uw[2]

    # proj is the "shadow" of the body vector along the observer's flat ground.
    proj = math.hypot(pn, pw)

    # Calculate az = azimuth (compass direction clockwise from East.)
    if proj > 0.0:
        # If the body is not exactly straight up/down, it has an azimuth.
        # Invert the angle to produce degrees eastward from north.
        az = math.degrees(-math.atan2(pw, pn))
        if az < 0:
            az += 360
    else:
        # The body is straight up/down, so it does not have an azimuth.
        # Report an arbitrary but reasonable value.
        az = 0.0

    # zd = the angle of the body away from the observer's zenith.
    zd = math.degrees(math.atan2(proj, pz))
    hor_ra = ra
    hor_dec = dec

    if refraction != Refraction.Airless:
        zd0 = zd
        refr = RefractionAngle(refraction, 90.0 - zd)
        zd -= refr
        if refr > 0.0 and zd > 3.0e-4:
            zdrad = math.radians(zd)
            sinzd = math.sin(zdrad)
            coszd = math.cos(zdrad)
            zd0rad = math.radians(zd0)
            sinzd0 = math.sin(zd0rad)
            coszd0 = math.cos(zd0rad)

            pr = [(((p[j] - coszd0 * uz[j]) / sinzd0)*sinzd + uz[j]*coszd) for j in range(3)]
            proj = math.hypot(pr[0], pr[1])
            if proj > 0:
                hor_ra = _RAD2HOUR * math.atan2(pr[1], pr[0])
                if hor_ra < 0:
                    hor_ra += 24
            else:
                hor_ra = 0
            hor_dec = math.degrees(math.atan2(pr[2], proj))

    return HorizontalCoordinates(az, 90.0 - zd, hor_ra, hor_dec)

def RefractionAngle(refraction: Refraction, altitude: float) -> float:
    """Calculates the amount of "lift" to an altitude angle caused by atmospheric refraction.

    Given an altitude angle and a refraction option, calculates
    the amount of "lift" caused by atmospheric refraction.
    This is the number of degrees higher in the sky an object appears
    due to lensing of the Earth's atmosphere.
    This function works best near sea level.
    To correct for higher elevations, call #Atmosphere for that
    elevation and multiply the refraction angle by the resulting relative density.

    Parameters
    ----------
    refraction : Refraction
        The option for selecting whether to correct for atmospheric lensing.
        If `Refraction.Normal`, a well-behaved refraction model is used.
        If `Refraction.Airless`, no refraction correct is performed.
        `Refraction.JplHorizons` is used only for compatibility testing
        with the JPL Horizons online tool.
        Any other value raises an exception.
    altitude : float
        The number of degrees above (positive) or below (negative) the
        horizon an object is, before being corrected for refraction.

    Returns
    -------
    float
        The number of additional degrees of altitude an object appears
        to have, due to atmospheric refraction, depending on the
        option selected by the `refraction` parameter.
    """
    if altitude < -90.0 or altitude > +90.0:
        return 0.0      # No attempt to correct an invalid altitude

    if refraction in (Refraction.Normal, Refraction.JplHorizons):
        # http://extras.springer.com/1999/978-1-4471-0555-8/chap4/horizons/horizons.pdf
        # JPL Horizons says it uses refraction algorithm from
        # Meeus "Astronomical Algorithms", 1991, p. 101-102.
        # I found the following Go implementation:
        # https://github.com/soniakeys/meeus/blob/master/v3/refraction/refract.go
        # This is a translation from the function "Saemundsson" there.
        # I found experimentally that JPL Horizons clamps the angle to 1 degree below the horizon.
        # This is important because the 'refr' formula below goes crazy near hd = -5.11.
        hd = max(altitude, -1.0)
        refr = (1.02 / math.tan(math.radians((hd+10.3/(hd+5.11))))) / 60.0

        if refraction == Refraction.Normal and altitude < -1.0:
            # In "normal" mode we gradually reduce refraction toward the nadir
            # so that we never get an altitude angle less than -90 degrees.
            # When horizon angle is -1 degrees, the factor is exactly 1.
            # As altitude approaches -90 (the nadir), the fraction approaches 0 linearly.
            refr *= (altitude + 90.0) / 89.0
    elif refraction == Refraction.Airless:
        # The caller does not want refraction correction.
        refr = 0.0
    else:
        raise Error('Inalid refraction option')
    return refr

class EclipticCoordinates:
    """Ecliptic angular and Cartesian coordinates.

    Coordinates of a celestial body as seen from the center of the Sun (heliocentric),
    oriented with respect to the plane of the Earth's orbit around the Sun (the ecliptic).

    Attributes
    ----------
    vec : Vector
        Ecliptic cartesian vector with the following components:
        x: in the direction of the equinox along the ecliptic plane.
        y: Cartesian y-coordinate: in the ecliptic plane 90 degrees prograde from the equinox.
        z: Cartesian z-coordinate: perpendicular to the ecliptic plane. Positive is north.
    elat : float
        Latitude in degrees north (positive) or south (negative) of the ecliptic plane.
    elon : float
        Longitude in degrees around the ecliptic plane prograde from the equinox.
    """
    def __init__(self, vec: Vector, elat: float, elon: float) -> None:
        self.vec = vec
        self.elat = elat
        self.elon = elon

    def __repr__(self) -> str:
        return 'EclipticCoordinates({}, elat={}, elon={})'.format(repr(self.vec), self.elat, self.elon)

def _RotateEquatorialToEcliptic(pos: List[float], obliq_radians: float, time: Time) -> EclipticCoordinates:
    cos_ob = math.cos(obliq_radians)
    sin_ob = math.sin(obliq_radians)
    ex = +pos[0]
    ey = +pos[1]*cos_ob + pos[2]*sin_ob
    ez = -pos[1]*sin_ob + pos[2]*cos_ob
    xyproj = math.hypot(ex, ey)
    if xyproj > 0.0:
        elon = math.degrees(math.atan2(ey, ex))
        if elon < 0.0:
            elon += 360.0
    else:
        elon = 0.0
    elat = math.degrees(math.atan2(ez, xyproj))
    vec = Vector(ex, ey, ez, time)
    return EclipticCoordinates(vec, elat, elon)

def SunPosition(time: Time) -> EclipticCoordinates:
    """Calculates geocentric ecliptic coordinates for the Sun.

    This function calculates the position of the Sun as seen from the Earth.
    The returned value includes both Cartesian and spherical coordinates.
    The x-coordinate and longitude values in the returned object are based
    on the *true equinox of date*: one of two points in the sky where the instantaneous
    plane of the Earth's equator at the given date and time (the *equatorial plane*)
    intersects with the plane of the Earth's orbit around the Sun (the *ecliptic plane*).
    By convention, the apparent location of the Sun at the March equinox is chosen
    as the longitude origin and x-axis direction, instead of the one for September.

    `SunPosition` corrects for precession and nutation of the Earth's axis
    in order to obtain the exact equatorial plane at the given time.

    This function can be used for calculating changes of seasons: equinoxes and solstices.
    In fact, the function #Seasons does use this function for that purpose.

    Parameters
    ----------
    time : Time
        The date and time for which to calculate the Sun's position.

    Returns
    -------
    EclipticCoordinates
        The ecliptic coordinates of the Sun using the Earth's true equator of date.
    """
    # Correct for light travel time from the Sun.
    # Otherwise season calculations (equinox, solstice) will all be early by about 8 minutes!
    adjusted_time = time.AddDays(-1.0 / C_AUDAY)
    earth2000 = _CalcEarth(adjusted_time)
    sun2000 = [-earth2000.x, -earth2000.y, -earth2000.z]

    # Convert to equatorial Cartesian coordinates of date.
    stemp = _precession(sun2000, adjusted_time, _PrecessDir.From2000)
    sun_ofdate = _nutation(stemp, adjusted_time, _PrecessDir.From2000)

    # Convert equatorial coordinates to ecliptic coordinates.
    true_obliq = math.radians(adjusted_time._etilt().tobl)
    return _RotateEquatorialToEcliptic(sun_ofdate, true_obliq, time)


def _sun_offset(targetLon: float, time: Time) -> float:
    ecl = SunPosition(time)
    return _LongitudeOffset(ecl.elon - targetLon)

def SearchSunLongitude(targetLon: float, startTime: Time, limitDays: float) -> Optional[Time]:
    """Searches for the time when the Sun reaches an apparent ecliptic longitude as seen from the Earth.

    This function finds the moment in time, if any exists in the given time window,
    that the center of the Sun reaches a specific ecliptic longitude as seen from the center of the Earth.

    This function can be used to determine equinoxes and solstices.
    However, it is usually more convenient and efficient to call #Seasons
    to calculate all equinoxes and solstices for a given calendar year.

    The function searches the window of time specified by `startTime` and `startTime+limitDays`.
    The search will return `None` if the Sun never reaches the longitude `targetLon` or
    if the window is so large that the longitude ranges more than 180 degrees within it.
    It is recommended to keep the window smaller than 10 days when possible.

    Parameters
    ----------
    targetLon : float
         The desired ecliptic longitude in degrees, relative to the true equinox of date.
         This may be any value in the range [0, 360), although certain values have
         conventional meanings:
         0 = March equinox, 90 = June solstice, 180 = September equinox, 270 = December solstice.
    startTime : Time
         The date and time for starting the search for the desired longitude event.
    limitDays : float
         The real-valued number of days, which when added to `startTime`, limits the
         range of time over which the search looks.
         It is recommended to keep this value between 1 and 10 days.
         See remarks above for more details.

    Returns
    -------
    Time or `None`
    """
    t2 = startTime.AddDays(limitDays)
    return Search(_sun_offset, targetLon, startTime, t2, 0.01)


class AtmosphereInfo:
    """Information about idealized atmospheric variables at a given elevation.

    Attributes
    ----------
    pressure : float
        Atmospheric pressure in pascals.
    temperature : float
        Atmospheric temperature in kelvins.
    density : float
        Atmospheric densitive relative to sea level.
    """
    def __init__(self, pressure:float, temperature:float, density:float) -> None:
        self.pressure = pressure
        self.temperature = temperature
        self.density = density

    def __repr__(self) -> str:
        return 'AtmosphereInfo({} Pa, {} K, {})'.format(self.pressure, self.temperature, self.density)


def Atmosphere(elevationMeters: float) -> AtmosphereInfo:
    """Calculates U.S. Standard Atmosphere (1976) variables as a function of elevation.

    This function calculates idealized values of pressure, temperature, and density
    using the U.S. Standard Atmosphere (1976) model.
    1. COESA, U.S. Standard Atmosphere, 1976, U.S. Government Printing Office, Washington, DC, 1976.
    2. Jursa, A. S., Ed., Handbook of Geophysics and the Space Environment, Air Force Geophysics Laboratory, 1985.
    See:
    https://hbcp.chemnetbase.com/faces/documents/14_12/14_12_0001.xhtml
    https://ntrs.nasa.gov/api/citations/19770009539/downloads/19770009539.pdf
    https://www.ngdc.noaa.gov/stp/space-weather/online-publications/miscellaneous/us-standard-atmosphere-1976/us-standard-atmosphere_st76-1562_noaa.pdf

    Parameters
    ----------
    elevationMeters : float
        The elevation above sea level at which to calculate atmospheric variables.
        Must be in the range -500 to +100000, or an exception will occur.

    Returns
    -------
    AtmosphereInfo
    """
    P0 = 101325.0     # pressure at sea level [pascals]
    T0 = 288.15       # temperature at sea level [kelvins]
    T1 = 216.65       # temperature between 20 km and 32 km [kelvins]

    if elevationMeters < -500.0 or elevationMeters > 100000.0:
        raise Error('Invalid elevationMeters value: {}'.format(elevationMeters))

    if elevationMeters <= 11000.0:
        temperature = T0 - 0.0065*elevationMeters
        pressure = P0 * (T0 / temperature)**(-5.25577)
    elif elevationMeters <= 20000.0:
        temperature = T1
        pressure = 22632.0 * math.exp(-0.00015768832 * (elevationMeters - 11000.0))
    else:
        temperature = T1 + 0.001*(elevationMeters - 20000.0)
        pressure = 5474.87 * (T1 / temperature)**(34.16319)

    # The density is calculated relative to the sea level value.
    # Using the ideal gas law PV=nRT, we deduce that density is proportional to P/T.
    density = (pressure / temperature) / (P0 / T0)
    return AtmosphereInfo(pressure, temperature, density)

@enum.unique
class Direction(enum.Enum):
    """Indicates whether a body is rising above or setting below the horizon.

    Specifies the direction of a rising or setting event for a body.
    For example, `Direction.Rise` is used to find sunrise times,
    and `Direction.Set` is used to find sunset times.

    Values
    ------
    Rise:   First appearance of a body as it rises above the horizon.
    Set:    Last appearance of a body as it sinks below the horizon.
    """
    Rise = +1
    Set  = -1

class _AscentInfo:
    def __init__(self, tx: Time, ty: Time, ax: float, ay: float) -> None:
        self.tx = tx
        self.ty = ty
        self.ax = ax
        self.ay = ay

    def __str__(self) -> str:
        return 'AscentInfo(tx={}, ty={}, ax={}, ay={})'.format(self.tx, self.ty, self.ax, self.ay)

class _altitude_context:
    def __init__(self, body: Body, direction: Direction, observer: Observer, bodyRadiusAu: float, targetAltitude: float) -> None:
        self.body = body
        self.direction = direction
        self.observer = observer
        self.bodyRadiusAu = bodyRadiusAu
        self.targetAltitude = targetAltitude

def _altdiff(context: _altitude_context, time: Time) -> float:
    ofdate = Equator(context.body, time, context.observer, True, True)
    hor = Horizon(time, context.observer, ofdate.ra, ofdate.dec, Refraction.Airless)
    altitude = hor.altitude + math.degrees(math.asin(context.bodyRadiusAu / ofdate.dist))
    return float(context.direction.value)*(altitude - context.targetAltitude)

def _MaxAltitudeSlope(body: Body, latitude: float) -> float:
    # Calculate the maximum possible rate that this body's altitude
    # could change [degrees/day] as seen by this observer.
    # First use experimentally determined extreme bounds for this body
    # of how much topocentric RA and DEC can ever change per rate of time.
    # We need minimum possible d(RA)/dt, and maximum possible magnitude of d(DEC)/dt.
    # Conservatively, we round d(RA)/dt down, d(DEC)/dt up.
    # Then calculate the resulting maximum possible altitude change rate.

    if not (-90.0 <= latitude <= +90.0):
        raise Error('Invalid geographic latitude: {}'.format(latitude))

    if body == Body.Moon:
        deriv_ra  = +4.5
        deriv_dec = +8.2
    elif body == Body.Sun:
        deriv_ra  = +0.8
        deriv_dec = +0.5
    elif body == Body.Mercury:
        deriv_ra  = -1.6
        deriv_dec = +1.0
    elif body == Body.Venus:
        deriv_ra  = -0.8
        deriv_dec = +0.6
    elif body == Body.Mars:
        deriv_ra  = -0.5
        deriv_dec = +0.4
    elif body in [Body.Jupiter, Body.Saturn, Body.Uranus, Body.Neptune, Body.Pluto]:
        deriv_ra  = -0.2
        deriv_dec = +0.2
    elif _UserDefinedStar(body):
        # The minimum allowed heliocentric distance of a user-defined star
        # is one light-year. This can cause a tiny amount of parallax (about 0.001 degrees).
        # Also, including stellar aberration (22 arcsec = 0.006 degrees), we provide a
        # generous safety buffer of 0.008 degrees.
        deriv_ra  = -0.008
        deriv_dec = +0.008
    elif body == Body.Earth:
        raise EarthNotAllowedError()
    else:
        raise InvalidBodyError(body)

    latrad = math.radians(latitude)
    return abs(((360.0 / _SOLAR_DAYS_PER_SIDEREAL_DAY) - deriv_ra)*math.cos(latrad)) + abs(deriv_dec*math.sin(latrad))


def _FindAscent(depth: int, context: _altitude_context, max_deriv_alt: float, t1: Time, t2: Time, a1: float, a2: float) -> Optional[_AscentInfo]:
    # See if we can find any time interval where the altitude-diff function
    # rises from non-positive to positive.

    if a1 < 0.0 and a2 >= 0.0:
        # Trivial success case: the endpoints already rise through zero.
        return _AscentInfo(t1, t2, a1, a2)

    if a1 >= 0.0 and a2 < 0.0:
        # Trivial failure case: Assume Nyquist condition prevents an ascent.
        return None

    if depth > 17:
        # Safety valve: do not allow unlimited recursion.
        # This should never happen if the rest of the logic is working correctly,
        # so fail the whole search if it does happen. It's a bug!
        raise InternalError()

    # Both altitudes are on the same side of zero: both are negative, or both are non-negative.
    # There could be a convex "hill" or a concave "valley" that passes through zero.
    # In polar regions sometimes there is a rise/set or set/rise pair within minutes of each other.
    # For example, the Moon can be below the horizon, then the very top of it becomes
    # visible (moonrise) for a few minutes, then it moves sideways and down below
    # the horizon again (moonset). We want to catch these cases.
    # However, for efficiency and practicality concerns, because the rise/set search itself
    # has a 0.1 second threshold, we do not worry about rise/set pairs that are less than
    # one second apart. These are marginal cases that are rendered highly uncertain
    # anyway, due to unpredictable atmospheric refraction conditions (air temperature and pressure).

    dt = t2.ut - t1.ut
    if dt * _SECONDS_PER_DAY < 1.0:
        return None

    # Is it possible to reach zero from the altitude that is closer to zero?
    da = min(abs(a1), abs(a2))

    # Without loss of generality, assume |a1| <= |a2|.
    # (Reverse the argument in the case |a2| < |a1|.)
    # Imagine you have to "drive" from a1 to 0, then back to a2.
    # You can't go faster than max_deriv_alt. If you can't reach 0 in half the time,
    # you certainly don't have time to reach 0, turn around, and still make your way
    # back up to a2 (which is at least as far from 0 than a1 is) in the time interval dt.
    # Therefore, the time threshold is half the time interval, or dt/2.
    if da > max_deriv_alt*(dt / 2):
        # Prune: the altitude cannot change fast enough to reach zero.
        return None

    # Bisect the time interval and evaluate the altitude at the midpoint.
    tmid = Time((t1.ut + t2.ut)/2)
    amid = _altdiff(context, tmid)

    return (
        _FindAscent(1+depth, context, max_deriv_alt, t1, tmid, a1, amid) or
        _FindAscent(1+depth, context, max_deriv_alt, tmid, t2, amid, a2)
    )


def _InternalSearchAltitude(body: Body, observer: Observer, direction: Direction, startTime: Time, limitDays: float, bodyRadiusAu: float, targetAltitude: float) -> Optional[Time]:
    if not (-90.0 <= targetAltitude <= +90.0):
        raise Error('Invalid target altitude angle: {}'.format(targetAltitude))

    RISE_SET_DT = 0.42  # 10.08 hours: Nyquist-safe for 22-hour period.
    max_deriv_alt = _MaxAltitudeSlope(body, observer.latitude)
    context = _altitude_context(body, direction, observer, bodyRadiusAu, targetAltitude)

    # We allow searching forward or backward in time.
    # But we want to keep t1 < t2, so we need a few if/else statements.
    t1 = startTime
    t2 = t1
    a1 = _altdiff(context, t1)
    a2 = a1

    while True:
        if limitDays < 0.0:
            t1 = t2.AddDays(-RISE_SET_DT)
            a1 = _altdiff(context, t1)
        else:
            t2 = t1.AddDays(+RISE_SET_DT)
            a2 = _altdiff(context, t2)

        ascent = _FindAscent(0, context, max_deriv_alt, t1, t2, a1, a2)
        if ascent:
            # We found a time interval [t1, t2] that contains an alt-diff
            # rising from negative a1 to non-negative a2.
            # Search for the time where the root occurs.
            time = Search(_altdiff, context, ascent.tx, ascent.ty, 0.1)
            if time:
                # Now that we have a solution, we have to check whether it goes outside the time bounds.
                if limitDays < 0.0:
                    if time.ut < startTime.ut + limitDays:
                        return None
                else:
                    if time.ut > startTime.ut + limitDays:
                        return None
                return time     # success!

            # The search should have succeeded. Something is wrong with the ascent finder!
            raise InternalError()

        # There is no ascent in this interval, so keep searching.
        if limitDays < 0.0:
            if t1.ut < startTime.ut + limitDays:
                return None
            t2 = t1
            a2 = a1
        else:
            if t2.ut > startTime.ut + limitDays:
                return None
            t1 = t2
            a1 = a2


def _HorizonDipAngle(observer: Observer, metersAboveGround: float) -> float:
    # Calculate the effective radius of the Earth at ground level below the observer.
    # Correct for the Earth's oblateness.
    phi = math.radians(observer.latitude)
    sinphi = math.sin(phi)
    cosphi = math.cos(phi)
    c = 1.0 / math.hypot(cosphi, sinphi*_EARTH_FLATTENING)
    s = c * (_EARTH_FLATTENING * _EARTH_FLATTENING)
    ht_km = (observer.height - metersAboveGround) / 1000.0     # height of ground above sea level
    ach = _EARTH_EQUATORIAL_RADIUS_KM*c + ht_km
    ash = _EARTH_EQUATORIAL_RADIUS_KM*s + ht_km
    radius_m = 1000.0 * math.hypot(ach*cosphi, ash*sinphi)

    # Correct refraction of a ray of light traveling tangent to the Earth's surface.
    # Based on: https://www.largeformatphotography.info/sunmooncalc/SMCalc.js
    # which in turn derives from:
    # Sweer, John. 1938.  The Path of a Ray of Light Tangent to the Surface of the Earth.
    # Journal of the Optical Society of America 28 (September):327-329.

    # k = refraction index
    k = 0.175 * (1.0 - (6.5e-3/283.15)*(observer.height - (2.0/3.0)*metersAboveGround))**3.256

    # Calculate how far below the observer's horizontal plane the observed horizon dips.
    return math.degrees(-(math.sqrt(2*(1 - k)*metersAboveGround / radius_m) / (1 - k)))



def SearchRiseSet(body: Body, observer: Observer, direction: Direction, startTime: Time, limitDays: float, metersAboveGround: float = 0.0) -> Optional[Time]:
    """Searches for the next time a celestial body rises or sets as seen by an observer on the Earth.

    This function finds the next rise or set time of the Sun, Moon, or planet other than the Earth.
    Rise time is when the body first starts to be visible above the horizon.
    For example, sunrise is the moment that the top of the Sun first appears to peek above the horizon.
    Set time is the moment when the body appears to vanish below the horizon.
    Therefore, this function adjusts for the apparent angular radius of the observed body
    (significant only for the Sun and Moon).

    This function corrects for typical atmospheric refraction, which causes celestial
    bodies to appear higher above the horizon than they would if the Earth had no atmosphere.
    It also adjusts for the apparent angular radius of the observed body (significant only for the Sun and Moon).
    Astronomy Engine uses a correction of 34 arcminutes. Real-world refraction varies based
    on air temperature, pressure, and humidity; such weather-based conditions are outside
    the scope of Astronomy Engine.

    Note that rise or set may not occur in every 24 hour period.
    For example, near the Earth's poles, there are long periods of time where
    the Sun stays below the horizon, never rising.
    Also, it is possible for the Moon to rise just before midnight but not set during the subsequent 24-hour day.
    This is because the Moon sets nearly an hour later each day due to orbiting the Earth a
    significant amount during each rotation of the Earth.
    Therefore callers must not assume that the function will always succeed.

    Parameters
    ----------
    body : Body
        The Sun, Moon, any planet other than the Earth, or a user-defined star
        that was created by a call to #DefineStar.
    observer : Observer
        The location where observation takes place.
    direction : Direction
        Either `Direction.Rise` to find a rise time or `Direction.Set` to find a set time.
    startTime : Time
        The date and time at which to start the search.
    limitDays : float
        Limits how many days to search for a rise or set time, and defines
        the direction in time to search. When `limitDays` is positive, the
        search is performed into the future, after `startTime`.
        When negative, the search is performed into the past, before `startTime`.
        To limit a rise or set time to the same day, you can use a value of 1 day.
        In cases where you want to find the next rise or set time no matter how far
        in the future (for example, for an observer near the south pole), you can
        pass in a larger value like 365.
    metersAboveGround : float
        Default value = 0.0.
        Usually the observer is located at ground level. Then this parameter
        should be zero. But if the observer is significantly higher than ground
        level, for example in an airplane, this parameter should be a positive
        number indicating how far above the ground the observer is.
        An exception occurs if `metersAboveGround` is negative.

    Returns
    -------
    Time or `None`
        If the rise or set time is found within the specified time window,
        this function returns that time. Otherwise, it returns `None`.
    """
    if not math.isfinite(metersAboveGround) or metersAboveGround < 0.0:
        raise Error('Invalid value for metersAboveGround: {}'.format(metersAboveGround))

    # Determine the radius of the body to be observed.
    if body == Body.Sun:
        bodyRadiusAu = _SUN_RADIUS_AU
    elif body == Body.Moon:
        bodyRadiusAu = _MOON_EQUATORIAL_RADIUS_AU
    else:
        bodyRadiusAu = 0.0

    # Calculate atmospheric density at ground level.
    atmos = Atmosphere(observer.height - metersAboveGround)

    # Calculate the apparent angular dip of the horizon.
    dip = _HorizonDipAngle(observer, metersAboveGround)

    # Correct refraction for objects near the horizon, using atmospheric density at the ground.
    altitude = dip - (_REFRACTION_NEAR_HORIZON * atmos.density)

    # Search for the top of the body crossing the corrected altitude angle.
    return _InternalSearchAltitude(body, observer, direction, startTime, limitDays, bodyRadiusAu, altitude)


def VectorFromSphere(sphere: Spherical, time: Time) -> Vector:
    """Converts spherical coordinates to Cartesian coordinates.

    Given spherical coordinates and a time at which they are valid,
    returns a vector of Cartesian coordinates. The returned value
    includes the time, as required by all `Time` objects.

    Parameters
    ----------
    sphere : Spherical
        Spherical coordinates to be converted.
    time : Time
        The time that should be included in the returned vector.

    Returns
    -------
    Vector
        The vector form of the supplied spherical coordinates.
    """
    radlat = math.radians(sphere.lat)
    radlon = math.radians(sphere.lon)
    rcoslat = sphere.dist * math.cos(radlat)
    return Vector(
        rcoslat * math.cos(radlon),
        rcoslat * math.sin(radlon),
        sphere.dist * math.sin(radlat),
        time
    )


def CombineRotation(a: RotationMatrix, b: RotationMatrix) -> RotationMatrix:
    """Creates a rotation based on applying one rotation followed by another.

    Given two rotation matrices, returns a combined rotation matrix that is
    equivalent to rotating based on the first matrix, followed by the second.

    Parameters
    ----------
    a : RotationMatrix
        The first rotation to apply.
    b : RotationMatrix
        The second rotation to apply.

    Returns
    -------
    RotationMatrix
        The combined rotation matrix.
    """
    # Use matrix multiplication: c = b*a.
    # We put 'b' on the left and 'a' on the right because,
    # just like when you use a matrix M to rotate a vector V,
    # you put the M on the left in the product M*V.
    # We can think of this as 'b' rotating all the 3 column vectors in 'a'.

    return RotationMatrix([
        [
            b.rot[0][0]*a.rot[0][0] + b.rot[1][0]*a.rot[0][1] + b.rot[2][0]*a.rot[0][2],
            b.rot[0][1]*a.rot[0][0] + b.rot[1][1]*a.rot[0][1] + b.rot[2][1]*a.rot[0][2],
            b.rot[0][2]*a.rot[0][0] + b.rot[1][2]*a.rot[0][1] + b.rot[2][2]*a.rot[0][2]
        ],
        [
            b.rot[0][0]*a.rot[1][0] + b.rot[1][0]*a.rot[1][1] + b.rot[2][0]*a.rot[1][2],
            b.rot[0][1]*a.rot[1][0] + b.rot[1][1]*a.rot[1][1] + b.rot[2][1]*a.rot[1][2],
            b.rot[0][2]*a.rot[1][0] + b.rot[1][2]*a.rot[1][1] + b.rot[2][2]*a.rot[1][2]
        ],
        [
            b.rot[0][0]*a.rot[2][0] + b.rot[1][0]*a.rot[2][1] + b.rot[2][0]*a.rot[2][2],
            b.rot[0][1]*a.rot[2][0] + b.rot[1][1]*a.rot[2][1] + b.rot[2][1]*a.rot[2][2],
            b.rot[0][2]*a.rot[2][0] + b.rot[1][2]*a.rot[2][1] + b.rot[2][2]*a.rot[2][2]
        ]
    ])


def RotateVector(rotation: RotationMatrix, vector: Vector) -> Vector:
    """Applies a rotation to a vector, yielding a rotated vector.

    This function transforms a vector in one orientation to a vector
    in another orientation.

    Parameters
    ----------
    rotation : RotationMatrix
        A rotation matrix that specifies how the orientation of the vector is to be changed.
    vector : Vector
        The vector whose orientation is to be changed.

    Returns
    -------
    Vector
        A vector in the orientation specified by `rotation`.
    """
    return Vector(
        rotation.rot[0][0]*vector.x + rotation.rot[1][0]*vector.y + rotation.rot[2][0]*vector.z,
        rotation.rot[0][1]*vector.x + rotation.rot[1][1]*vector.y + rotation.rot[2][1]*vector.z,
        rotation.rot[0][2]*vector.x + rotation.rot[1][2]*vector.y + rotation.rot[2][2]*vector.z,
        vector.t
    )

def Rotation_EQJ_EQD(time: Time) -> RotationMatrix:
    """Calculates a rotation matrix from J2000 mean equator (EQJ) to equatorial of-date (EQD).

    This is one of the family of functions that returns a rotation matrix
    for converting from one orientation to another.
    Source: EQJ = equatorial system, using equator at J2000 epoch.
    Target: EQD = equatorial system, using equator of the specified date/time.

    Parameters
    ----------
    time : Time
        The date and time at which the Earth's equator defines the target orientation.

    Returns
    -------
    RotationMatrix
        A rotation matrix that converts EQJ to EQD at `time`.
    """
    prec = _precession_rot(time, _PrecessDir.From2000)
    nut = _nutation_rot(time, _PrecessDir.From2000)
    return CombineRotation(prec, nut)


def Rotation_EQJ_ECT(time: Time) -> RotationMatrix:
    """Calculates a rotation matrix from J2000 mean equator (EQJ) to true ecliptic of date (ECT).

    This is one of the family of functions that returns a rotation matrix
    for converting from one orientation to another.
    Source: EQJ = equatorial system, using equator at J2000 epoch.
    Target: ECT = ecliptic system, using true equinox of the specified date/time.

    Parameters
    ----------
    time : Time
        The date and time at which the Earth's equator defines the target orientation.

    Returns
    -------
    RotationMatrix
        A rotation matrix that converts EQJ to ECT at `time`.
    """
    rot  = Rotation_EQJ_EQD(time)
    step = Rotation_EQD_ECT(time)
    return CombineRotation(rot, step)

def Rotation_EQD_ECT(time: Time) -> RotationMatrix:
    """Calculates a rotation matrix from equator of date (EQD) to true ecliptic of date (ECT).

    This is one of the family of functions that returns a rotation matrix
    for converting from one orientation to another.
    Source: EQD = equator of date.
    Target: ECT = true ecliptic of date.

    Parameters
    ----------
    time : Time
        The date and time of the equator/ecliptic conversion.

    Returns
    -------
    RotationMatrix
        A rotation matrix that converts EQD to ECT.
    """
    et = _e_tilt(time)
    tobl = math.radians(et.tobl)
    c = math.cos(tobl)
    s = math.sin(tobl)
    return RotationMatrix([
        [1.0, 0.0, 0.0],
        [0.0,  +c,  -s],
        [0.0,  +s,  +c]
    ])
