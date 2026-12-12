"""Offline checks for the optional torch profile, without model weights or a GPU."""

import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock


@unittest.skipUnless(find_spec("torchtune"), "install the torch extra")
class FinetuneRuntimeTests(unittest.TestCase):
    def test_tokens_and_label_mask(self):
        """Keep truncated completion and chat tokens aligned with the loss labels."""
        from datasets import Dataset
        from torchtune.data import CROSS_ENTROPY_IGNORE_IDX

        from nearai.finetune.messages import MessagesDataset
        from nearai.finetune.text_completion import TextCompletionDataset

        tokens = [1, 2, 3, 4]
        tokenizer = Mock()
        tokenizer.encode.return_value = tokens
        tokenizer.tokenize_messages.return_value = (tokens, [True, True, False, False])
        with tempfile.TemporaryDirectory() as tmp:
            Dataset.from_list([{"text": "sample", "messages": [{"role": "user", "content": "Hello"}]}]).save_to_disk(
                tmp
            )
            self.assertEqual(
                TextCompletionDataset(tokenizer, tmp, max_seq_len=4)[0],
                {"tokens": tokens[:3], "labels": tokens[:3]},
            )
            tokenizer.encode.assert_called_once_with(text="sample", add_bos=True, add_eos=True)
            self.assertEqual(
                MessagesDataset(tokenizer, tmp, max_seq_len=4)[0],
                {"tokens": tokens[:3], "labels": [CROSS_ENTROPY_IGNORE_IDX, CROSS_ENTROPY_IGNORE_IDX, 3]},
            )

    def test_llama_configs(self):
        """Resolve every component of both fresh and resumed training configs."""
        from omegaconf import OmegaConf
        from torchtune.config import validate

        config_dir = Path(__file__).resolve().parents[2] / "etc" / "finetune"
        for size in ("8b", "70b"):
            template = (config_dir / f"llama3-{size}.yml").read_text()
            for resume in (False, True):
                with self.subTest(size=size, resume=resume):
                    cfg = OmegaConf.create(
                        template.format(
                            TOKENIZER="unused",
                            MODEL="unused",
                            RECIPE_CHECKPOINT="fixture" if resume else "null",
                            RESUME_FROM_CHECKPOINT=resume,
                            CHECKPOINT_OUTPUT_DIR="checkpoint",
                            DATASET_ARGS="  _component_: nearai.finetune.text_completion.dataset\n  source: fixture",
                            LOGGING_OUTPUT_DIR="logs",
                        )
                    )
                    validate(cfg)
                    self.assertEqual(cfg.checkpointer.should_load_recipe_state, resume)
                    self.assertEqual(cfg.resume_from_checkpoint, resume)
