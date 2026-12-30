"""Map the four supported Digital Monster layouts."""
from . import bases,digimon

def find(data):
    if len(data)==2*bases.WORDS_EMU:
        return digimon.find(data)
