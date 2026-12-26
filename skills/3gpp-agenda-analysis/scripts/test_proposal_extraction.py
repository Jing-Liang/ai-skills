"""Regression for manuscript titles split from their actual proposal paragraphs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from extract_proposal_inventory import canonical, extract_block, title_like


class SplitProposalTests(unittest.TestCase):
    def test_deduplication_preserves_formula_operators(self):
        minus='(Srxlev - SrxlevRef) > 0'
        plus='(Srxlev + SrxlevRef) > 0'
        self.assertNotEqual(canonical(minus),canonical(plus))
        self.assertEqual(canonical('- '+minus),minus)
        self.assertEqual(canonical('+ '+plus),plus)

    def test_title_continues_into_action_but_not_next_section(self):
        lines = ['**Proposal 4a: Pain-Point-Area Identification**', '',
                 '**Network provides prediction parameters; UE determines entry using historical RSRP.**', '',
                 '**RLM/RLF**', '', 'Unrelated discussion.']
        text,end,number=extract_block(lines,0)
        self.assertEqual(number,'4a')
        self.assertIn('Network provides prediction parameters',text)
        self.assertIn('historical RSRP.',text)
        self.assertNotIn('RLM/RLF',text)
        self.assertEqual(end,2)
        self.assertFalse(title_like(text))

    def test_complete_proposal_does_not_take_next_bold_discussion(self):
        lines=['**Proposal 1: Support cell reselection.**','',
               '**The network provides further background in this discussion.**']
        text,end,number=extract_block(lines,0)
        self.assertEqual(number,'1')
        self.assertEqual(end,0)
        self.assertEqual(text,'Support cell reselection.')

    def test_unresolved_title_is_flaggable(self):
        text,_,_=extract_block(['**Proposal 4b: Solution**','','# Next topic'],0)
        self.assertTrue(title_like(text))

    def test_repeated_body_conclusion_keep_original_suffix_labels(self):
        body=('**Proposal 4a: Pain-Point-Area Identification**\n\n'
              '**Network provides prediction parameters; UE determines entry using historical RSRP.**\n\n'
              '**Proposal 4b: Solution**\n\n'
              '**UE prediction can support preparation of subsequent mobility actions.**\n')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source.md'
            source.write_text('# Discussion\n\n'+body+'\n# Conclusion\n\n'+body)
            manifest=root/'manifest.json';output=root/'inventory.json'
            manifest.write_text(json.dumps({'documents':[{'tdoc':'R2-2600001','company':'A',
                                                           'clean_markdown':str(source)}]}))
            subprocess.run([sys.executable,str(Path(__file__).with_name('extract_proposal_inventory.py')),
                            '--manifest',str(manifest),'--output',str(output)],
                           check=True,capture_output=True,text=True)
            data=json.loads(output.read_text());items=data['items']
            self.assertEqual([p['label'] for p in items],['Proposal 4a','Proposal 4b'])
            self.assertTrue(all(len(p['occurrences'])==2 for p in items))
            self.assertTrue(all(not p['extraction_warnings'] for p in items))
            self.assertTrue(all(p['review_status']=='pending' for p in items))


if __name__=='__main__':
    unittest.main()
