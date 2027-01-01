# Merge into the user's files, and take out only our part

REAPER keeps keys, menus and settings in files that also hold what the user has set up. The installer puts our entries among them, one
by one, and writes into `manifest.json` in the backup which are ours and what each one replaced. Uninstalling takes out only these and
brings the replaced ones back. Putting whole files there and restoring the backup would be much simpler, but everything the user changed
in between would be lost. The old file comes back as a whole only when nothing in it was changed since the installation.

## Consequences

- People uninstall with backups that old versions wrote, so the form of these records must not change.
- A new kind of file needs both ways, `put` and `take`, in `installer/merge.py`. Only that file knows the form of the records; the
  others ask it what a record says.
