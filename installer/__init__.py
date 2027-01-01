"""The parts of install.py that stand on their own. install.py is the program: start reading there.

- names.py: the names of our files, scripts and actions, today's and those of earlier versions
- preferences.py: the settings of REAPER that an installation changes
- text.py: the files as lines and as sections, without losing a byte
- merge.py: how our keys, menus, settings and start line get into a file of the user, and out
  again. Only this one knows the form of the records about that
- user_menus.py: toolbars and menus that the user has changed since the installation
- older_reaper.py: what is left out for REAPERs that are older than the menus and keys
- running.py: which REAPER is running, with which folder
- messages.py: the texts for the user

Like install.py they use nothing but the standard library of Python 3.11.
"""
