import contextlib
import itertools
import hashlib
import json
from pathlib import Path
import math
import re
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import numpy as np
from diversity import calculate_diversity, pair_distance, preprocess_game, evaluate_games, InstructionsParser, MODELS, load_game, chunks_for

class Mathematics(unittest.TestCase):
    def test_identical_orthogonal_opposite_and_symmetric(self):
        for a,b,expected in [([1,0],[1,0],0),([1,0],[0,1],1),([1,0],[-1,0],2)]:
            self.assertAlmostEqual(pair_distance(a,b)["raw_distance"],expected)
            self.assertAlmostEqual(pair_distance(a,b)["normalized_distance"],expected/2)
            self.assertEqual(pair_distance(a,b),pair_distance(b,a))
    def test_pair_counts_self_exclusion_duplicates_and_mixture(self):
        self.assertEqual(calculate_diversity([[1,0]]*10)["pair_count"],45)
        self.assertEqual(calculate_diversity([[1,0],[0,1]])["pair_count"],1)
        result=calculate_diversity([[1,0],[1,0],[0,1]],True)
        self.assertEqual(result["game_count"],3)
        self.assertEqual(result["pair_count"],3)
        self.assertAlmostEqual(result["raw_diversity"],2/3)
        self.assertEqual([row[i] for i,row in enumerate(result["distance_matrix"])],[0,0,0])
        self.assertGreater(result["raw_diversity"],calculate_diversity([[1,0]]*3)["raw_diversity"])
    def test_permutations_and_non_unit_vectors(self):
        vectors=[[10,0],[0,3],[-100,0]]
        expected=calculate_diversity(vectors)["raw_diversity"]
        for ordering in itertools.permutations(vectors): self.assertEqual(calculate_diversity(ordering)["raw_diversity"],expected)
        self.assertEqual(pair_distance([1e300,0],[0,1e300])["raw_distance"],1)
    def test_invalid_inputs(self):
        for value in [[],[[1,0]],[[],[]],[[0,0],[1,0]],[[float('nan'),0],[1,0]],[[float('inf'),0],[1,0]],[[1,0],[1]],[["bad"],[1]]]:
            with self.subTest(value=value),self.assertRaises(ValueError): calculate_diversity(value)
    def test_bounds_and_independent_reference(self):
        vectors=np.random.default_rng(21).normal(size=(10,128))
        expected=[]
        for i in range(len(vectors)):
            for j in range(i+1,len(vectors)):
                a,b=vectors[i],vectors[j]
                cosine=sum(float(x)*float(y) for x,y in zip(a,b))/(math.sqrt(sum(float(x)**2 for x in a))*math.sqrt(sum(float(x)**2 for x in b)))
                expected.append(1-max(-1,min(1,cosine)))
        result=calculate_diversity(vectors,True)
        self.assertAlmostEqual(result["raw_diversity"],sum(expected)/len(expected),places=14)
        self.assertTrue(all(0<=p["normalized"]<=1 for p in result["pairwise_distances"]))

class Preprocessing(unittest.TestCase):
    def test_cosmetics_missing_fields_and_deterministic_key_order(self):
        a={"title":"A","theme":"space","mechanics":{"jump":"hold to rise","fuel":"jump consumes fuel"}}
        b={"mechanics":{"fuel":"jump consumes fuel","jump":"hold to rise"},"title":"B","theme":"forest"}
        self.assertEqual(preprocess_game(a)["text"],preprocess_game(b)["text"])
        self.assertNotIn("space",preprocess_game(a)["text"])
        with self.assertRaises(ValueError): preprocess_game({"title":"Only a title"})
        self.assertIn("description:",preprocess_game("Jump to the exit")["text"])
    def test_html_never_executes_or_includes_scripts_hidden_text_and_title(self):
        parser=InstructionsParser();parser.feed('<head><title>Space Joe</title></head><h1>Joe</h1><script>secrets()</script><div hidden>story</div><p>Jump consumes fuel; reach the exit.</p>')
        self.assertEqual(parser.text,['Jump consumes fuel; reach the exit.'])
    def test_formatter_metadata_and_relationships(self):
        result=preprocess_game({"genres":["Strategy"],"categories":["Co-op","Achievements"],"tags":["Deckbuilding"],"mechanics":"Cards consume energy; winning a fight lets players add cards."})["text"]
        self.assertTrue(result.startswith('Genres: Strategy. Tags: Deckbuilding. Modes: Co-op.'))
        self.assertIn('winning a fight lets players add cards',result)
    def test_extracted_sidecars_are_consumed_with_warnings_and_stale_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            game=Path(directory)/'test.html'
            game.write_text('<script>jump()</script>',encoding='utf-8')
            sidecar=game.with_suffix('.gameplay.json')
            sidecar.write_text(json.dumps({'mechanics':['Jump spends energy.'],'_extraction':{'sourceSha256':hashlib.sha256(game.read_bytes()).hexdigest(),'uncertainties':['Winning condition not found.']}}),encoding='utf-8')
            result=preprocess_game(load_game(game))
            self.assertIn('Jump spends energy',result['text'])
            self.assertTrue(any('inferred by an LLM' in warning for warning in result['warnings']))
            game.write_text('changed source',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'stale'):load_game(game)

class EmbeddingInfrastructure(unittest.TestCase):
    def test_chunks_keep_original_characters_and_shrink_expanding_boundary_encodings(self):
        class Tokenizer:
            def __call__(self,text,**kwargs):
                return {'input_ids':list(range(len(text))),'offset_mapping':[(i,i+1) for i in range(len(text))]}
            def encode(self,text,**kwargs):
                # Simulate a boundary that re-encodes into additional tokens.
                return list(range(len(text)+3+(2 if kwargs.get('add_special_tokens') else 0)))
            def num_special_tokens_to_add(self,**kwargs):return 2
            def decode(self,*args,**kwargs):raise AssertionError('Never decode token slices')
        class Model:
            max_seq_length=128
            tokenizer=Tokenizer()
        text='jumpFuelIdentifier##尾 😀 café '*30
        model=Model();chunks,count=chunks_for(text,model)
        self.assertEqual(''.join(piece for piece,_ in chunks),text)
        self.assertEqual(count,len(text))
        self.assertTrue(all(len(model.tokenizer.encode(piece,add_special_tokens=True))<=128 for piece,_ in chunks))
        self.assertEqual(chunks,chunks_for(text,model)[0])

    def test_batching_caching_chunking_and_duplicate_preservation_without_models(self):
        class Tokenizer:
            def __call__(self,text,**kwargs):
                words=list(re.finditer(r'\S+',text))
                return {'input_ids':list(range(len(words))),'offset_mapping':[(word.start(),word.end()) for word in words]}
            def encode(self,text,add_special_tokens=False,**kwargs): return text.split()+(['SEP','CLS'] if add_special_tokens else [])
            def decode(self,tokens,**kwargs): return ' '.join(tokens)
            def num_special_tokens_to_add(self,**kwargs): return 2
        class Model:
            max_seq_length=128
            tokenizer=Tokenizer()
            calls=0
            def encode(self,texts,**kwargs):
                self.calls+=1
                return np.tile(np.arange(1,129,dtype=float),(len(texts),1))
        model=Model()
        games=[{"mechanics":" ".join(['jump']*400)}]*10
        with tempfile.TemporaryDirectory() as cache,patch('diversity.load_model',return_value=model),patch.dict(sys.modules,{'torch':types.SimpleNamespace(inference_mode=contextlib.nullcontext)}):
            first=evaluate_games(games,cache_dir=cache)
            second=evaluate_games(games,cache_dir=cache)
        self.assertEqual(model.calls,1)
        self.assertEqual(first['pair_count'],45)
        self.assertEqual(second['normalized_diversity'],0)
        self.assertEqual(first['inputs'][0]['chunk_count'],4)
        self.assertTrue(first['inputs'][0]['truncation_detected'])
        self.assertEqual(first['model_revision'],MODELS['gamespace']['revision'])

if __name__=='__main__':unittest.main()
