"""The public editor accepts only these original editions."""
PUBLIC = True
CLASSIC = ('P1J', 'P1-EN-retail', 'P2J')
DIGITAL = {
    "eac3c98bf623cfcfb751b165e0707de43216b745e4abbf5621cd37e169dbb2d9": "DIGI-V1",
    "9a8458c11c66d3e71a7b94bc426eb791a2404be1b8e4c925b42290a8cb3330c7": "DIGI-V2",
    "059df7ee74de7e26a9df9f7f9d82bcd87af4c47af180728e44f3c3d056289db3": "DIGI-V3",
    "3b7eae59a7469e941b6059a3c0b03123aabb13e4e7ea20bd02fabfff2320890e": "DIGI-V4",
}
MODELS = (*CLASSIC, *DIGITAL.values())
UNSUPPORTED = ("Choose an original Japanese P1 or P2, retail English P1, "
               "or Digital Monster V1, V2, V3 or V4. Translations, alternate "
               "revisions and edited ROMs are unsupported.")
