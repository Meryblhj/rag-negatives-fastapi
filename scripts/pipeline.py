"""Run the corpus stages locally, without downloads or model training."""
import clean_docs
import create_chunks
import extract_docs
import quality


def main():
    extract_docs.audit_sources()
    # Fail before changing cleaned outputs if the tokenizer is unavailable.
    create_chunks.get_tokenizer()
    clean_docs.main()
    create_chunks.main()
    quality.main()


if __name__ == "__main__":
    main()
