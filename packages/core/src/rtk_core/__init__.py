"""resume-toolkit core: the contracts every package and plugin shares.

Versions (see VERSIONING.md):
  __version__     this package (the monorepo moves in lockstep)
  PLUGIN_API      the plugin interface; a plugin declares the API it targets and
                  the registry refuses one this core doesn't support
  CONFIG_VERSION  the layout of user/toolkit.toml; older files get a clear message
"""

__version__ = "0.0.1"
PLUGIN_API = 1
SUPPORTED_PLUGIN_APIS = frozenset({1})
CONFIG_VERSION = 1
