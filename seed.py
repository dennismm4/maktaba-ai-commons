"""Create three original CC0-1.0 demo documents, initially as drafts."""
import argparse
from pathlib import Path
import database

ROOT=Path(__file__).resolve().parent
SAMPLES=[('Solar Study Notes', '01_solar.txt'),
         ('Kiswahili Digital Literacy Notes', '02_kiswahili.txt'),
         ('Community Library Catalogue Notes', '03_catalogue.txt')]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--db',default=str(ROOT/'maktaba.db'))
    parser.add_argument('--approve',action='store_true',help='Explicitly approve the 3 seeded documents')
    args=parser.parse_args()
    database.initialize(args.db)
    if database.documents(args.db):
        print('Database already has documents; nothing seeded. Delete the demo .db if you want a fresh start.')
        return
    for title, filename in SAMPLES:
        text=(ROOT/'documents'/filename).read_text(encoding='utf-8')
        doc_id=database.add_document(args.db,title=title,body=text,creator='Maktaba AI Commons demo authorship',license='CC0-1.0 (original demonstration text)')
        if args.approve:
            database.set_status(args.db,doc_id,'approved')
        print(f'Seeded #{doc_id}: {title} [{"approved" if args.approve else "draft"}]')

if __name__=='__main__': main()
