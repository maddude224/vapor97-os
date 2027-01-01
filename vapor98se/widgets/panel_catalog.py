"""Control Panel in Windows 98 SE order, followed by Memphis desktop widgets.

Use panel_icons/<stem>.png for large icons and <stem>16.png for small icons.
The 32px and 16px resources are separate originals from the Windows 98 archive.
The small ODBC, Clock, Calendar, Disk Usage and History icons use the nearest
period artwork when the original resource was available only at 32px.
"""

# Each item names its existing applet module or leaves the module unset.
APPLETS = (
    ("Accessibility Options", "access", None),
    ("Add New Hardware", "hardware", None),
    ("Add/Remove Programs", "programs", None),
    ("Date/Time", "datetime", None),
    ("Desktop Themes", "themes", None),
    ("Display", "display", "display"),
    ("Fonts", "fonts", None),
    ("Game Controllers", "games", None),
    ("Internet Options", "internet", None),
    ("Keyboard", "keyboard", "keyboard"),
    ("Modems", "modems", None),
    ("Mouse", "mouse", "mouse"),
    ("Multimedia", "multimedia", None),
    ("Network", "network", "network_settings"),
    ("ODBC Data Sources (32bit)", "odbc", None),
    ("Passwords", "passwords", "passwords"),
    ("Power Management", "power", None),
    ("Printers", "printer", None),
    ("Regional Settings", "regional", None),
    ("Sounds", "sounds", None),
    ("System", "system", "system_properties"),
    ("Telephony", "telephony", None),
    ("Users", "users", None),
    ("Memphis Update", "update", "updater"),
)

# Keep the original panel order, including the optional audio analyzer.
WIDGETS = {
    "MediaCard": ("CD Player", "player"),
    "AudioCard": ("Spectrum Analyzer", "spectrum"),
    "ClockCard": ("Date and Time", "clock"),
    "CalendarCard": ("Calendar", "calendar"),
    "NetCard": ("Network Speed", "speed"),
    "DiskCard": ("Disk Usage", "disk"),
    "RingsCard": ("System Resources", "resources"),
    "GraphCard": ("Performance History", "history"),
    "TodoCard": ("Tasks", "tasks"),
}
