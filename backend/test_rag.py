
import unittest

from pathlib import Path

from tempfile import TemporaryDirectory

from unittest.mock import patch

import numpy as np

from rag.vector_store import (
    initialize_vector_store,
    replace_source,
    search_vectors
)


class TestVectorStore(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        db_path = (
            Path(self.directory.name)
            / "test_knowledge.db"
        )

        patcher = patch(
            "rag.vector_store.KNOWLEDGE_DB",
            db_path
        )

        patcher.start()

        self.addCleanup(patcher.stop)

        initialize_vector_store()

        self.chunk = {
            "source": "runbooks/test.md",

            "source_type": "runbooks",

            "title": "Test runbook",

            "chunk_index": 0,

            "text": "Database connection error"
        }


    def test_similarity_search(self):

        vector = np.array(
            [1.0, 0.0, 0.0],
            dtype=np.float32
        )

        replace_source(
            self.chunk["source"],
            [self.chunk],
            [vector]
        )

        results = search_vectors(
            vector,
            top_k=1
        )

        self.assertEqual(
            len(results),
            1
        )

        self.assertAlmostEqual(
            results[0]["score"],
            1.0
        )


    def test_threshold(self):

        vector = np.array(
            [1.0, 0.0, 0.0],
            dtype=np.float32
        )

        replace_source(
            self.chunk["source"],
            [self.chunk],
            [vector]
        )

        query = np.array(
            [0.0, 1.0, 0.0],
            dtype=np.float32
        )

        results = search_vectors(
            query,
            min_score=0.5
        )

        self.assertEqual(
            results,
            []
        )


    def test_replace_source(self):

        vector = np.array(
            [1.0, 0.0, 0.0],
            dtype=np.float32
        )

        for _ in range(2):

            replace_source(
                self.chunk["source"],
                [self.chunk],
                [vector]
            )

        results = search_vectors(
            vector,
            top_k=10
        )

        self.assertEqual(
            len(results),
            1
        )


if __name__ == "__main__":

    unittest.main()
