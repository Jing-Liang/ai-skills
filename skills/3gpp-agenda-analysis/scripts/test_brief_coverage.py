"""Regression cases for editorial omission records; semantics still need review."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from build_brief import coverage_review, validate


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        src = Path(self.temp.name)/'source.md'
        src.write_text('Support PLMN broadcast. Study fast CA measurement timing.')
        self.manifest = {'documents': [{'tdoc': 'R2-2600001', 'clean_markdown': str(src),
                         'clean_sha256': hashlib.sha256(src.read_bytes()).hexdigest()}]}
        self.ids = ['R2-2600001-P001', 'R2-2600001-P002']
        self.inventory = {'document_reviews': [{'tdoc':'R2-2600001', 'semantic_review_status':'reviewed'}],
            'items': [dict(proposal_id=p, tdoc='R2-2600001', source_kind='company-proposal',
                           company='A', label=f'Proposal {n+1}',
                           proposal_text=['Support PLMN broadcast.', 'Study fast CA measurement timing.'][n],
                           source_line_start=1, source_line_end=1,
                           review_status='reviewed') for n,p in enumerate(self.ids)]}
        self.brief = {'schema_version':'brief-3', 'title':'Test', 'scope_note':'Input snapshot',
            'analysis_scope':'PLMN selection, excluding fast CA measurement timing',
            'sections':[{'title':'Baseline', 'items':[{'id':'b01', 'label':'PLMN', 'points':[
                {'text':'支持广播 PLMN。', 'sources':[{'tdoc':'R2-2600001','company':'A'}],
                 'proposal_ids':[self.ids[0]], 'excerpts':[]}]}]}],
            'omitted_positions': {self.ids[1]: {'kind':'out_of_scope', 'reason':'Fast CA measurement timing',
                                  'scope_basis':'User requested PLMN selection only'}}}

    def errors(self):
        return validate(self.manifest, self.inventory, self.brief)['errors']

    def test_valid_scoped_report(self):
        self.assertEqual(self.errors(), [])

    def test_old_basic_function_omission_is_rejected(self):
        self.brief['omitted_positions'][self.ids[1]] = 'Basic function; not an enhancement'
        self.assertTrue(any('structured scope' in x for x in self.errors()))

    def test_scope_boundary_is_required(self):
        del self.brief['omitted_positions'][self.ids[1]]['scope_basis']
        self.assertTrue(any('scope_basis' in x for x in self.errors()))

    def test_duplicate_needs_retained_same_document_target(self):
        self.brief['omitted_positions'][self.ids[1]] = {'kind':'duplicate', 'reason':'Same point',
                                                        'covered_by':[self.ids[0]]}
        self.assertEqual(self.errors(), [])
        self.brief['omitted_positions'][self.ids[1]]['covered_by']=[self.ids[1]]
        self.assertTrue(any('retained same-document' in x for x in self.errors()))

    def test_v3_keeps_local_quote_checks(self):
        pt=self.brief['sections'][0]['items'][0]['points'][0]
        pt['excerpts']=[{'tdoc':'R2-2600001','text':'Support PLMN broadcast.',
                         'purpose':'mechanism','adds_detail':'Example only'}]
        self.assertTrue(any('local after anchor' in x for x in self.errors()))

    def test_review_exposes_both_retained_and_omitted_content(self):
        review=coverage_review(self.manifest, self.inventory, self.brief)
        for content in ['Support PLMN broadcast.', '支持广播 PLMN。',
                        'Study fast CA measurement timing.', 'User requested PLMN selection only']:
            self.assertIn(content, review)
        self.assertEqual(review.count('(R2-2600001-P001)'), 1)
        self.assertEqual(review.count('(R2-2600001-P002)'), 1)

    def test_stale_selected_list_warns_without_changing_stances(self):
        r=self.inventory['document_reviews'][0]
        r['selected_position_ids']=self.ids[:]
        result=validate(self.manifest, self.inventory, self.brief)
        self.assertEqual(result['errors'], [])
        self.assertTrue(any('selected_position_ids is stale' in w for w in result['warnings']))
        r['selected_position_ids']=self.ids[:1]
        self.assertEqual(validate(self.manifest, self.inventory, self.brief)['warnings'], [])


if __name__=='__main__':
    unittest.main()
