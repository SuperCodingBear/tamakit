# Digital Monster layout notes

The [Digital Monster map](../TamaKit-Studio/TamaKit/tamakit/digimon.py) reads the evolution table, text and sound layout from the selected local input. Studio identifies each original by its file fingerprint before editing.

| Field | RAM address or representation |
| --- | --- |
| Current character | 0x00B |
| Care mistakes | 0x031 |
| Overfeeds | 0x032 |
| Sleep disturbances | 0x033 |
| Training | 0x034 for ones and 0x035 for sixteens |

The virtual form shares the native ID used for link battles. A controlled branch probe establishes what happens from a chosen state. A normal care replay also has to reach that state with button presses.

[Editor guide](OTHER_PETS.md) · [Care rules](CARE_RULES.md)
