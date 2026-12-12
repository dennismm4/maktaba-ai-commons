"""Automated checks of registry status, index removal, and SQLite persistence."""
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import database

class KnowledgeWithdrawalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Path(self.tmp.name)/'test.db'
        database.initialize(self.db)
        self.doc_id=database.add_document(self.db,title='Special Solar Lesson',
                     creator='Test author',license='CC0-1.0',body='The rare sunbirdsolar fact is in this document only.')

    def tearDown(self):
        self.tmp.cleanup()

    def test_draft_is_not_searchable(self):
        self.assertEqual(database.search(self.db,'sunbirdsolar'), [])
        self.assertFalse(database.raw_index_contains(self.db,self.doc_id))

    def test_approval_makes_content_searchable(self):
        database.set_status(self.db,self.doc_id,'approved')
        self.assertEqual(database.search(self.db,'sunbirdsolar')[0]['id'],self.doc_id)

    def test_withdrawal_removes_search_and_index(self):
        database.set_status(self.db,self.doc_id,'approved')
        database.set_status(self.db,self.doc_id,'withdrawn')
        self.assertEqual(database.search(self.db,'sunbirdsolar'),[])
        self.assertFalse(database.raw_index_contains(self.db,self.doc_id))

    def test_withdrawal_persists_after_reopening_database(self):
        database.set_status(self.db,self.doc_id,'approved')
        database.set_status(self.db,self.doc_id,'withdrawn')
        # Every function opens a new SQLite connection, simulating restart.
        database.initialize(self.db)
        self.assertEqual(database.search(self.db,'sunbirdsolar'),[])
        self.assertEqual(database.documents(self.db)[0]['status'],'withdrawn')

    def test_reapproval_explicitly_restores_access(self):
        database.set_status(self.db,self.doc_id,'withdrawn')
        database.set_status(self.db,self.doc_id,'approved')
        self.assertEqual(len(database.search(self.db,'sunbirdsolar')),1)

    def test_approved_sources_only_even_if_fts_is_out_of_sync(self):
        database.set_status(self.db,self.doc_id,'approved')
        # Simulate stale index: authoritative status still blocks retrieval.
        with database.connect(self.db) as db:
            db.execute("UPDATE documents SET status='withdrawn' WHERE id=?",(self.doc_id,))
        self.assertEqual(database.search(self.db,'sunbirdsolar'),[])

    def test_second_document_remains_searchable(self):
        second=database.add_document(self.db,title='Other lesson',body='Another sunbirdsolar lesson',creator='Test',license='CC0-1.0')
        database.set_status(self.db,self.doc_id,'approved')
        database.set_status(self.db,second,'approved')
        database.set_status(self.db,self.doc_id,'withdrawn')
        self.assertEqual([r['id'] for r in database.search(self.db,'sunbirdsolar')],[second])

    def test_injection_like_search_does_not_escape_approval_filter(self):
        database.set_status(self.db,self.doc_id,'approved')
        database.set_status(self.db,self.doc_id,'withdrawn')
        self.assertEqual(database.search(self.db,'sunbirdsolar OR status approved'),[])

    def test_kiswahili_unicode_search(self):
        second=database.add_document(self.db,title='Kiswahili',body='Wanafunzi wanajifunza kutumia kibodi.',creator='Test',license='CC0-1.0')
        database.set_status(self.db,second,'approved')
        self.assertEqual(database.search(self.db,'wanafunzi')[0]['id'],second)

    def test_metadata_validation(self):
        with self.assertRaises(ValueError):
            database.add_document(self.db,title='',body='content',creator='A',license='CC0')

    def test_audit_trail_contains_status_changes(self):
        database.set_status(self.db,self.doc_id,'approved')
        database.set_status(self.db,self.doc_id,'withdrawn')
        self.assertEqual([e['action'] for e in database.audit_events(self.db)],['created_draft','approved','withdrawn'])

if __name__=='__main__': unittest.main()
