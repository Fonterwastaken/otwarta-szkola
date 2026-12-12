"""Validate an XML file against an explicitly supplied trusted XSD; never certifies compliance."""
import argparse
from pathlib import Path

def validate(xml,xsd):
    from lxml import etree
    parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False)
    doc=etree.parse(str(xml),parser);schema=etree.XMLSchema(etree.parse(str(xsd),parser));schema.assertValid(doc)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('xml',type=Path);p.add_argument('xsd',type=Path);a=p.parse_args();validate(a.xml,a.xsd);print('XML passes supplied schema; this is not legal certification')
