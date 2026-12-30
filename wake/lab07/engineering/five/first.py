"""First development sweep."""

from field import development
from series import save, study
from station import clear


def first():
    return study("clear", development(), clear, 108, remove_chip=True)


if __name__ == "__main__":
    save(first())
