"""Files as lines and as sections, without losing a byte.

Files are handled as bytes seen through latin-1. There every byte is one letter, so every encoding,
every line end and every broken letter comes out as it went in.
"""

import hashlib
import re


def read_file(path):
    """the bytes of a file, None when there is none"""
    try:
        with open(path, "rb") as f:
            return f.read()
    except (FileNotFoundError, NotADirectoryError):
        return None


def sha(content):
    """the checksum that a record keeps of a file; None stands for: there is no file"""
    return None if content is None else hashlib.sha256(content).hexdigest()


def lines(content):
    """the lines of a file, each with its line end"""
    return re.findall(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+$", content.decode("latin-1"))


def join(some_lines):
    return "".join(some_lines).encode("latin-1")


def eol(some_lines):
    """the line end that most of these lines have"""
    windows = sum(line.endswith("\r\n") for line in some_lines)
    return "\r\n" if windows * 2 > len(some_lines) else "\n"


def closed(some_lines):
    """gives the last line its line end, so that something can follow. Changes the list and returns
    it"""
    if some_lines and not some_lines[-1].endswith(("\n", "\r")):
        some_lines[-1] += eol(some_lines)
    return some_lines


def section_name(line):
    """the name in a line like [name], None for all other lines"""
    line = line.strip()
    if line.startswith("[") and line.endswith("]"):
        return line[1:-1]
    return None


class Ini:
    """A file like reaper.ini. Lines that nobody changes keep every byte. Names are the same in
    small and capital letters"""

    def __init__(self, content):
        self.lines = lines(content or b"")

    def section(self, name):
        """(first line after the header, line after the last one), None when there is no such
        section"""
        first = None
        for number, line in enumerate(self.lines):
            found = section_name(line)
            if found is None:
                continue
            if first is not None:
                return first, number
            if found.lower() == name.lower():
                first = number + 1
        return None if first is None else (first, len(self.lines))

    def find(self, section, key):
        """the number of the line of this key, None when there is none"""
        for number in range(*(self.section(section) or (0, 0))):
            name, equals, _ = self.lines[number].partition("=")
            if equals and name.strip().lower() == key.lower():
                return number
        return None

    def get(self, section, key):
        number = self.find(section, key)
        if number is None:
            return None
        return self.lines[number].split("=", 1)[1].rstrip("\r\n")

    def set(self, section, key, value):
        """None takes the line out"""
        number = self.find(section, key)
        if value is None:
            if number is not None:
                del self.lines[number]
        elif number is not None:
            old = self.lines[number]
            line_end = old[len(old.rstrip("\r\n")) :]
            self.lines[number] = old.split("=", 1)[0] + "=" + value + line_end
        else:
            self._add(section, key, value)

    def _add(self, section, key, value):
        """a new line at the end of its section, before the empty lines there"""
        line_end = eol(self.lines)
        line = f"{key}={value}{line_end}"
        place = self.section(section)
        if not place:
            closed(self.lines)
            self.lines += [f"[{section}]{line_end}", line]
            return
        first, number = place
        while number > first and not self.lines[number - 1].strip():
            number -= 1
        if number == len(self.lines):
            closed(self.lines)
        self.lines.insert(number, line)

    def drop_empty(self, section):
        """takes out a section that holds nothing any more"""
        place = self.section(section)
        if place and not any(line.strip() for line in self.lines[place[0] : place[1]]):
            del self.lines[place[0] - 1 : place[1]]

    def bytes(self):
        return join(self.lines)
