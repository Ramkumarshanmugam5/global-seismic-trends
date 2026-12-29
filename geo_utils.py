"""Regex-based country extraction + country -> continent mapping."""
import re

import numpy as np
import pandas as pd

US_STATES = {
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
    "Florida", "Georgia (US)", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
    "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
    "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico",
    "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania",
    "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont",
    "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming", "Puerto Rico Region",
}
US_ABBR = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "HI", "ID", "IL", "IN", "IA", "KS", "KY",
    "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC",
    "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}
ALIASES = {
    "Burma": "Myanmar", "MX": "Mexico", "Fiji Islands": "Fiji", "Burma (Myanmar)": "Myanmar", "Türkiye": "Turkey", "Turkiye": "Turkey",
    "Russian Federation": "Russia", "The Bahamas": "Bahamas", "Macedonia": "North Macedonia",
    "Kermadec Islands": "New Zealand", "Kermadec Islands, New Zealand": "New Zealand",
    "Czechia": "Czech Republic", "East Timor": "Timor-Leste", "Dem. Rep. of the Congo": "Democratic Republic of the Congo",
    "Federated States of Micronesia": "Micronesia", "Mariana Islands": "Northern Mariana Islands",
}
# 1) "10 km SW of Town, Country"  -> capture text after the LAST comma
RE_AFTER_COMMA = re.compile(r",\s*([^,]+)$")
# 2) "37 km NNE of Town" (no comma)  -> remove the distance/direction prefix
RE_PREFIX = re.compile(r"^\d+(?:\.\d+)?\s*km\s+[NSEW]{1,3}\s+of\s+", re.I)
# 3) "off the west coast of X", "offshore X", "near the coast of X"
RE_OFFSHORE = re.compile(r"^(?:off(?:shore)?(?: the)?(?: (?:north|south|east|west|northern|southern|eastern|western))?(?: coast of)?|near the (?:east |west |north |south )?coast of)\s+(.+)$", re.I)
# 3b) "south of the Fiji Islands", "northwest of X"
RE_DIRECTION = re.compile(r"^(?:north|south|east|west|northeast|northwest|southeast|southwest) of (?:the )?(.+)$", re.I)
# 3c) "northern Peru", "central Chile" (only applied when the rest is a known country)
RE_PART = re.compile(r"^(?:(?:north|south|east|west)(?:ern)?|central)\s+(.+)$", re.I)
# 4) trailing generic words
RE_SUFFIX = re.compile(r"\s+(?:region|area)$", re.I)


def extract_country(place) -> str:
    if not isinstance(place, str) or not place.strip():
        return "Unknown"
    p = place.strip()
    p = re.sub(r"\s+earthquake(\s+sequence)?$", "", p, flags=re.I)
    p = re.sub(r"^(19|20)\d{2}\s+", "", p)
    p = p.replace("Kahramanmaras", "Turkey")
    m = RE_AFTER_COMMA.search(p)
    c = m.group(1).strip() if m else RE_PREFIX.sub("", p).strip()
    mo = RE_OFFSHORE.match(c) or RE_DIRECTION.match(c)
    if mo:
        c = mo.group(1).strip()
    c = RE_SUFFIX.sub("", c).strip()
    if c in US_ABBR or c in US_STATES:
        return "United States"
    c = ALIASES.get(c, c)
    if c not in COUNTRY_TO_CONTINENT:
        part = RE_PART.match(c)
        rest = part.group(1) if part else c.rsplit(" Island of ", 1)[-1]
        if rest in COUNTRY_TO_CONTINENT:
            c = rest
    return c[:1].upper() + c[1:] if c else "Unknown"


_CONTINENTS = {
    "Asia": """Afghanistan,Armenia,Azerbaijan,Bangladesh,Bhutan,Brunei,Cambodia,China,Georgia,India,Indonesia,Iran,Iraq,
        Israel,Japan,Jordan,Kazakhstan,Kuwait,Kyrgyzstan,Laos,Lebanon,Malaysia,Mongolia,Myanmar,Nepal,North Korea,Oman,
        Pakistan,Philippines,Qatar,Russia,Saudi Arabia,Singapore,South Korea,Sri Lanka,Syria,Taiwan,Tajikistan,Thailand,
        Timor-Leste,Turkey,Turkmenistan,United Arab Emirates,Uzbekistan,Vietnam,Yemen,Cyprus,Hong Kong,Kuril Islands,
        Ryukyu Islands,Andaman Islands,Nicobar Islands,Bonin Islands,Volcano Islands,Banda Sea,Molucca Sea,Celebes Sea,Sulu Sea,
        Philippine Sea,Sea of Okhotsk,Kamchatka""",
    "Europe": """Albania,Austria,Belarus,Belgium,Bosnia and Herzegovina,Bulgaria,Croatia,Czech Republic,Denmark,Estonia,
        Finland,France,Germany,Greece,Hungary,Iceland,Ireland,Italy,Kosovo,Latvia,Lithuania,Malta,Moldova,Montenegro,
        Netherlands,North Macedonia,Norway,Poland,Portugal,Romania,Serbia,Slovakia,Slovenia,Spain,Sweden,Switzerland,
        Ukraine,United Kingdom,Svalbard,Azores,Aegean Sea,Crete,Jan Mayen""",
    "Africa": """Algeria,Angola,Botswana,Burundi,Cameroon,Chad,Comoros,Congo,Democratic Republic of the Congo,Djibouti,
        Egypt,Eritrea,Ethiopia,Gabon,Ghana,Kenya,Libya,Madagascar,Malawi,Mali,Mauritania,Morocco,Mozambique,Namibia,Niger,
        Nigeria,Rwanda,Somalia,South Africa,South Sudan,Sudan,Tanzania,Tunisia,Uganda,Zambia,Zimbabwe,Western Sahara,
        Mauritius,Reunion,Gulf of Aden""",
    "North America": """United States,Canada,Mexico,Guatemala,Belize,Honduras,El Salvador,Nicaragua,Costa Rica,Panama,Cuba,
        Jamaica,Haiti,Dominican Republic,Puerto Rico,Bahamas,Trinidad and Tobago,Barbados,Dominica,Grenada,Saint Lucia,
        Saint Vincent and the Grenadines,Antigua and Barbuda,Saint Kitts and Nevis,Anguilla,British Virgin Islands,
        U.S. Virgin Islands,Greenland,Cayman Islands,Montserrat,Guadeloupe,Martinique,Saint Martin,Sint Maarten,Bermuda,
        Gulf of California,Caribbean Sea,Alaska Peninsula,Aleutian Islands""",
    "South America": """Argentina,Bolivia,Brazil,Chile,Colombia,Ecuador,Guyana,Paraguay,Peru,Suriname,Uruguay,Venezuela,
        French Guiana,Falkland Islands""",
    "Oceania": """Australia,Fiji,Kiribati,Marshall Islands,Micronesia,Nauru,New Caledonia,New Zealand,Palau,Papua New Guinea,
        Samoa,American Samoa,Solomon Islands,Tonga,Tuvalu,Vanuatu,Guam,Northern Mariana Islands,Wallis and Futuna,
        French Polynesia,Cook Islands,Niue,Tokelau,Pitcairn Islands,Loyalty Islands,Santa Cruz Islands,Macquarie Island,
        Fiji Islands,Banks Islands,Bougainville,New Britain,New Ireland,Kermadec Islands,Tonga Islands,Samoa Islands""",
    "Antarctica": "Antarctica,Balleny Islands,Antarctic Peninsula",
}
COUNTRY_TO_CONTINENT = {
    name.strip(): cont for cont, names in _CONTINENTS.items() for name in names.replace("\n", " ").split(",") if name.strip()
}


def assign_continent(countries: pd.Series, lats: pd.Series) -> pd.Series:
    cont = countries.map(COUNTRY_TO_CONTINENT)
    cont = cont.where(~(cont.isna() & (lats < -60)), "Antarctica")
    return cont.fillna("Ocean/Other")
