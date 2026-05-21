import json
import random
import argparse

def main(input_path, output_path, seed, ratio):
    with open(input_path, 'r', encoding='utf-8') as f:
        lookup = json.load(f)

    items = list(lookup.items())
    # Set seed so tests are somewhat deterministic
    random.seed(seed)

    sample_size = int(len(items) * ratio)
    if sample_size > len(items):
        sample_size = len(items)

    sampled = random.sample(items, sample_size)

    goldens = [{"thai": k, "phonetic_cs": v} for k, v in sampled]

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(goldens, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(goldens)} entries to {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sample goldens from the lookup cache for testing.")
    parser.add_argument("--input", default="src/lookup.json", help="Path to input lookup dictionary (default: src/lookup.json)")
    parser.add_argument("--output", default="tests/test_goldens.json", help="Path to output goldens file (default: tests/test_goldens.json)")
    parser.add_argument("--seed", type=int, default=1337, help="Random seed for sampling (default: 1337)")
    parser.add_argument("--ratio", type=float, default=0.1, help="Sampling ratio (default: 0.1)")

    args = parser.parse_args()
    main(args.input, args.output, args.seed, args.ratio)
