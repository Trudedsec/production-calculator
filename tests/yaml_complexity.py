import yaml
from collections import defaultdict
from Core.Data.recipes import Production_Chain
from Core.Logic.RecipeBreakDown import BreakdownEngine

class YamlComplexityOrganizerTest:
    def __init__(self, yaml_path: str):

        self.chain = Production_Chain()

        try:
            with open(yaml_path, "r") as _f:
                data = yaml.safe_load(_f)
            if hasattr(self.chain, "production_chain"):
                self.chain.production_chain = data
        except Exception:

            pass
        self.engine = BreakdownEngine(self.chain)

    def analyze_complexity(self, product: str) -> int:
        """Find max depth of ingredient tree for complexity."""
        try:
            edges = self.engine.per_unit_tree(product)
            if not edges:
                return 0
            return max(edge.level for edge in edges)
        except Exception:
            return 0

    def build_complexity_groups(self):
        complexity_groups = defaultdict(dict)
        for product in self.chain.production_chain.keys():
            level = self.analyze_complexity(product)
            complexity_groups[f"COMPLEXITY_{level}"][product] = self.chain.production_chain[product]
        return complexity_groups

    def save_to_yaml(self, output_path: str):
        groups = self.build_complexity_groups()
        with open(output_path, "w") as f:
            yaml.dump({"complexities": dict(groups)}, f, sort_keys=False)
        print(f"✅ Complexity-sorted YAML exported to: {output_path}")

if __name__ == "__main__":
    src = "Core/Resources/production_chain.yaml"
    out = "Core/Resources/production_chain_grouped.yaml"
    organizer = YamlComplexityOrganizerTest(src)
    organizer.save_to_yaml(out)
