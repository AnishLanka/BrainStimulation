"""Turn the consolidated parts order into a file DigiKey's list upload accepts.

  python3 tools/parts_order.py && python3 tools/digikey_bom.py     (from the repository root)
    -> releases/DigiKey_BOM_4_channels.csv      upload at digikey.com > Lists > Upload a list  (NO header row)
    -> releases/DigiKey_BOM_from_lab_stock.csv  ordinary resistors and capacitors, to take from stock
    -> releases/Mouser_BOM_4_channels.csv       parts DigiKey could not supply; upload at mouser.com > BOM tool (NO header row)
    -> releases/Other_Purchases_4_channels.csv  hardware, charger and battery to buy by hand

Upload columns: 1 = Quantity, 2 = Manufacturer Part Number, 3 = Manufacturer, 4 = Customer Reference,
5 = Description, 6 = where the part number came from.

Ordinary resistors and capacitors are left out (the lab has them). Kept: 0.1 % resistors, power and
current-sense resistors, capacitors rated 50 V or more at 10 uF, 100 V or more, and 22 uF or larger.
SUBST holds replacements for part numbers DigiKey rejected, or showed as obsolete or out of stock, on the
2026-11-15 upload. Most replacements were NOT confirmed on DigiKey: check every line on the upload page.
"""
import csv
import math
import re

SRC = "releases/Parts_Order_4_channels.csv"
OUT = "releases/DigiKey_BOM_4_channels.csv"
STOCK = "releases/DigiKey_BOM_from_lab_stock.csv"
SKIP = "releases/Other_Purchases_4_channels.csv"
MOUSER_OUT = "releases/Mouser_BOM_4_channels.csv"

# Rows of the parts order that have no part number: (manufacturer part number, manufacturer, note)
FILL = {
    "2.54 mm male header strip, 40 pins": ("PRPC040SAAN-RC", "Sullins", "matched on DigiKey 2026-11-15"),
    "100n 100V 1206": ("C1206C104K1RACTU", "KEMET", "matched on DigiKey 2026-11-15"),
    "1u 100V 1206": ("C1206C105K1RACTU", "KEMET", "matched on DigiKey 2026-11-15"),
    "22u 1206": ("CL31A226KAHNNNE", "Samsung", "22 uF 25 V X5R 1206; not confirmed on DigiKey"),
    "1x20 2.54 mm female header": ("PPTC201LFBN-RC", "Sullins", "matched on DigiKey 2026-11-15"),
    "2.54 mm jumper cap": ("SPC02SYAN", "Sullins", "matched on DigiKey 2026-11-15"),
}
# Part numbers from the parts order that DigiKey did not accept as they are: old -> (new, manufacturer, note)
SUBST = {
    "ISOW7741DFM": ("ISOW7741DFMR", "Texas Instruments", "orderable (reel) form of the same part; not confirmed"),
    "1812L300/12GR": ("1812L300MR", "Littelfuse", "3 A hold, 6 V, 1812; found on DigiKey by search"),
    "SS14": ("SS14-E3/61T", "Vishay", "40 V 1 A Schottky, SMA; not confirmed"),
    "EEUEE2C101S": ("EEU-EE2C101S", "Panasonic", "same part, DigiKey spelling; not confirmed"),
    "RT0805BRD07150KL": ("ERA-6AEB154V", "Panasonic", "150 k 0.1 % 0805; not confirmed"),
    "TNPW1206787KBEEA": ("ERA-8AEB7873V", "Panasonic", "787 k 0.1 % 1206; original is reel-only; seen in stock by search"),
    "CRCW2512100RFKEG": ("RC2512FK-07100RL", "YAGEO", "100 R 1 W 2512; original out of stock; not confirmed"),
    "GRM31CR61C226KE15L": ("CL31A226KAHNNNE", "Samsung", "original is obsolete; 22 uF 25 V X5R 1206; not confirmed"),
    "GRM32ER61C476KE15L": ("TMK325ABJ476MM-T", "Taiyo Yuden", "original not for new designs; 47 uF 25 V X5R 1210; seen in stock by search"),
    "MSAST32MAB5476MPNDT1": ("TMK325ABJ476MM-T", "Taiyo Yuden", "original out of stock; 47 uF 25 V X5R 1210; seen in stock by search"),
    "C2012X5R1H106K125AC": ("GRM21BR61H106KE43L", "Murata", "original out of stock; 10 uF 50 V X5R 0805; not confirmed"),
    "AMC1350DWVR": ("AMC1350QDWVRQ1", "Texas Instruments", "automotive grade of the same part; original out of stock until Feb 2027"),
}
# Left out of the DigiKey file for a person to deal with.
BY_HAND = {
    "2.54 mm male header, 2 pins": "cut from the 40-pin strips (extra strips added to that line)",
    "2.54 mm male header, 3 pins": "cut from the 40-pin strips (extra strips added to that line)",
    "1.0-1.2 mm solid tinned wire, or single pins": "any 18 AWG (1.0 mm) solid tinned copper wire",
    "Battery: single-cell Li-ion pack, 3.7 V, 6 Ah or more, built-in protection": "safety item: needs 3 A continuous; the example packs are not clearly rated for it",
    "Charger: single-cell Li-ion, 4.2 V, 1 A": "safety item: must match the battery chosen (e.g. Adafruit 259, DigiKey 1528-1996-ND)",
    "M3 x 5 mm nylon standoff with 2 screws": "e.g. RAF M1252-3005-N on DigiKey, or an M3 nylon standoff kit",
}
# Where to buy the BY_HAND items: part -> (suggested shop, what to search for)
WHERE = {
    "1.0-1.2 mm solid tinned wire, or single pins": ("Amazon or DigiKey", "18 AWG solid tinned copper bus wire"),
    "Battery: single-cell Li-ion pack, 3.7 V, 6 Ah or more, built-in protection": ("not chosen", "1S Li-ion, 6 Ah or more, 3 A continuous discharge, protected"),
    "Charger: single-cell Li-ion, 4.2 V, 1 A": ("Adafruit or DigiKey", "Adafruit 259 (DigiKey 1528-1996-ND)"),
    "M3 x 5 mm nylon standoff with 2 screws": ("Amazon or DigiKey", "M3 nylon standoff kit, or RAF M1252-3005-N plus M3 x 6 nylon screws"),
}
# Parts to buy from Mouser because DigiKey had no match or no stock on 2026-11-15: part -> note
MOUSER = {
    "SS120 200V": "no DigiKey match; Mouser listing not confirmed. Any 200 V 1 A Schottky in SMA will do",
    "2.2u": "no DigiKey match; listed on Mouser",
    "IA0305S": "DigiKey out of stock until Feb 2027; Mouser stock not confirmed",
    "ESP32-S3-DevKitC-1-N8R8": "DigiKey out of stock until Aug 2027; listed on Mouser (356-EP32S3DVKTC1N8R8)",
}
# Ordinary values that are still worth buying: (reason)
SPECIAL = {
    "0R270 1%": "current sense", "100R 1W": "1 W", "100k 0.1%": "0.1 %", "100k 0.1% 1206": "0.1 %", "10k 0.1%": "0.1 %",
    "150k 0.1% 0805": "0.1 %", "1M 0.1% 0805": "0.1 %", "787k 0.1%": "0.1 %",
    "100n 100V": "100 V", "100n 100V 1206": "100 V", "100n 250V": "250 V", "100u 160V": "160 V electrolytic",
    "10u 100V": "100 V", "10u 50V": "50 V", "1u 100V 1206": "100 V", "22u 1206": "22 uF", "22u 16V": "22 uF",
    "47u 16V": "47 uF", "47u 25V": "47 uF",
}
# Requirements to respect when taking a part from stock.
STOCK_NOTE = {
    "30p 100V": "C0G, 100 V", "10p C0G 1206": "C0G, 100 V", "30p C0G 1206": "C0G",
    "100p 50V": "C0G", "68p 50V": "C0G", "1n C0G 0805": "C0G",
    "10u": "25 V or more", "10u 25V": "25 V or more, 1206", "2.2u 25V": "25 V or more", "1u 16V 0805": "16 V or more",
    "Dummy load resistor 2k 1% 0.5 W through-hole": "0.5 W", "Dummy load resistor 5k (4.99k) 1% 0.5 W through-hole": "0.5 W",
}


def is_rc(part, mpn):
    """True for a plain resistor or capacitor row of the parts order."""
    if "25-turn" in part or "mH" in part or " mm" in part or mpn.startswith("XFL") or part == "2.2u":
        return False
    return part.startswith("Dummy load resistor") or bool(re.match(r"^\d[\d.]*(R\d*|k|K|M|p|n|u|nF|uF|pF)?(\s|$)", part))


def main():
    rows = list(csv.DictReader(open(SRC)))
    mpn_col = [k for k in rows[0] if k.startswith("Manufacturer part number")][0]
    out, stock, skipped, mouser, cut_pins = {}, [], [], [], 0
    for r in rows:
        part, mpn, maker = r["Part"], r[mpn_col].strip(), r["Manufacturer"].strip()
        qty, used = int(r["Suggested order"]), r["Used on (per board x boards)"]
        if part in MOUSER:
            mouser.append([qty, mpn, maker, used[:48], part, MOUSER[part]])
            continue
        if part in BY_HAND:
            if "cut from" in BY_HAND[part]:
                cut_pins += int(r["Needed"]) * int(part.split(",")[1].split()[0])
            else:
                skipped.append([part, r["Needed"], WHERE[part][0], WHERE[part][1], BY_HAND[part]])
            continue
        if is_rc(part, mpn) and part not in SPECIAL:
            stock.append([part, r["Needed"], STOCK_NOTE.get(part, ""), used, mpn])
            continue
        source = "parts list"
        if part in FILL:
            mpn, maker, source = FILL[part][0], FILL[part][1], "chosen by script: " + FILL[part][2]
        if mpn in SUBST:
            source = "replaces %s: %s" % (mpn, SUBST[mpn][2])
            mpn, maker = SUBST[mpn][0], SUBST[mpn][1]
        if not mpn:
            skipped.append([part, r["Needed"], "", "", "no part number chosen"])
            continue
        if part in SPECIAL:
            source += " | kept: " + SPECIAL[part]
        if mpn in out:                       # same part used on two boards: one line
            out[mpn][0] += qty
            out[mpn][3] = (out[mpn][3] + "; " + used)[:48]
            out[mpn][4] += " + " + part
        else:
            out[mpn] = [qty, mpn, "" if maker == "TBD" else maker, used[:48], part, source]
    strips = math.ceil(cut_pins / 40.0)
    out["PRPC040SAAN-RC"][0] += strips
    out["PRPC040SAAN-RC"][5] += "; includes %d strip(s) for the %d loose header pins" % (strips, cut_pins)
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows(out.values())
    with open(STOCK, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Part", "Needed", "Must be", "Used on (per board x boards)", "Example part number"])
        w.writerows(stock)
    with open(SKIP, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Needed", "Where", "What to search for", "Note"])
        w.writerows(skipped)
    with open(MOUSER_OUT, "w", newline="") as f:
        csv.writer(f).writerows(mouser)
    print("%d lines -> %s" % (len(out), OUT))
    print("%d resistor/capacitor values from stock -> %s" % (len(stock), STOCK))
    print("%d lines -> %s" % (len(mouser), MOUSER_OUT))
    print("%d items by hand -> %s" % (len(skipped), SKIP))


if __name__ == "__main__":
    main()
