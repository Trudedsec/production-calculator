class Producer:
    def __init__(self,config: dict):
        self.B_slots = 32
        self.used_slots = 0
        self.initial_R = config["df_prod"]
        self.bec_qty = config["prod_bec_qty"]
        self.Output_Count = 1

    def Con_Req(self, recipe: dict[str, float], output_count: float | None = None):
        """connection configuration from used slots"""
        array = [
            (8, (0, 2)),      # 0 free slots
            (7, (3, 8)),      # 1 free slots
            (6, (9, 14)),     # 2 free slots
            (5, (15, 20)),    # 3 free slots
            (4, (21, 26)),    # 4 free slots
            (3, (27, 32))     # 5 free slots
        ]

        input_count = len([key for key in recipe if key != 'output'])

        if output_count is not None:
            Output_Count = output_count
        elif recipe.get("output", 0) >= 8:
            Output_Count = (recipe.get("output", 1))
        elif hasattr(self, "Output_Count") and getattr(self, "Output_Count", 0) >= 8:
            Output_Count = 8


            total_connections = input_count + Output_Count

            # Main rule — cap at 8 if exceeded
            if total_connections >= 8:
                over_value = total_connections - 8
                con_override = 8
            else:
                over_value = 0
                con_override = input_count + 1

            # Enforce lower/upper bounds (3–8 range)
            con_override = max(3, min(con_override, 8))

            slot_range = None
            for key, r in array:
                if key == con_override:
                    slot_range = r
                    break

            return {
                "con_override": con_override,       # final usable connections
                "total_raw": total_connections,      # raw calculated total
                "over_value": over_value,
                "inputs": input_count,
                "outputs": Output_Count,
                "array": slot_range
            }
