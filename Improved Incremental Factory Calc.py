import tkinter as tk
from tkinter import ttk
import numpy as np
import pandas as pd
from ttkthemes import ThemedTk
from PIL import Image, ImageTk
import time

# Constants for production chain (materials required to produce each unit and output per craft)
# Constants for the production chain (resources needed to produce 1 unit of a material, and output per craft)
PRODUCTION_CHAIN = {
    'Steel': {'Iron Plates': 5, 'output': 1},
    'Iron Plates': {'Iron Ore': 2, 'Coal': 0.2, 'output': 1},
    'Copper Plates': {'Copper Ore': 2, 'Coal': 0.2, 'output': 1},
    'Gears': {'Iron Plates': 1, 'output': 2},
    'Plastics': {'Petroleum Barrel': 1, 'Coal': 0.5, 'output': 3},
    'Silicon': {'Quartz': 3, 'Coal': 0.25, 'output': 1},
    'Low-k Dielectric': {'Silicon Dioxide': 1, 'Graphene': 2, 'output': 1},
    'High-k Dielectric': {'Hafnium Plate': 1, 'Low-k Dielectric': 1, 'Sulfur': 2, 'output': 1},
    'Copper Cables': {'Copper Plates': 1, 'output': 2},
    'HG Copper Cables': {'HG Copper Plates': 1, 'output': 2},
    'HG Copper Plates': {'Copper Ore': 10, 'Coal': 2, 'Oxygen': 0.5, 'output': 1},
    'Heat Sink': {'HG Copper Plates': 2, 'Aluminum': 3, 'output': 4},
    'Nanowires': {'Hafnium Plate': 1, 'Silicon Germanium': 1, 'Oxygen': 1, 'Graphene': 1.5, 'output': 1},
    'Germanium Sulfide': {'Germanium': 2, 'Sulfur': 2, 'output': 1},
    'Rocket Control Units': {
        'Gen5 Chip': 1,
        'Gen4 Chips': 5,
        'Gen3 Chips': 10,
        'Gen2 Chips': 25,
        'Gen1 Chips': 50,
        'output': 1
    },
    'Fuel Cell': {'Coal': 10, 'Petroleum': 10, 'output': 1},
    'Light Density Structures': {'Copper Plates': 20, 'Plastics': 5, 'Steel': 2, 'output': 1},
    'Rocket Parts': {
        'Fuel Cells': 4,
        'Light Density Structures': 4,
        'Rocket Control Units': 4,
        'output': 1
    },
    'Hafnium Plate': {'Hafnium Ore': 3, 'Coal Ash': 0.6, 'Oxygen': 0.2, 'output': 1},
    'Satellite': {
        'Copper Plates': 300,
        'Iron Plates': 180,
        'Plastics': 300,
        'Gen5 Chips': 100,
        'Fuel Cells': 50,
        'Steel': 300,
        'output': 1
    },
    'Gen1 Chip': {'Silicon': 2, 'Copper Cables': 3, 'output': 1},
    'Gen2 Chip': {'Silicon Dioxide': 1, 'Copper Cables': 5, 'Aluminum': 1, 'output': 1},
    'Gen3 Chip': {
        'Low-k Dielectric': 1,
        'Copper Cables': 7,
        'Aluminum': 3,
        'Phenolic Resin': 1,
        'output': 1
    },
    'Gen4 Chip': {
        'High-k Dielectric': 1,
        'HG Copper Cables': 3,
        'Heat Sink': 1,
        'Phenolic Resin': 1,
        'Silicon Germanium': 1,
        'output': 1
    },
    'Gen5 Chip': {
        'Metal Gate': 1,
        'HG Copper Cables': 5,
        'Heat Sinks': 3,
        'AP Material': 2,
        'Nanowires': 2,
        'Germanium Sulfide': 3,
        'output': 1
    }
}

# Sciences
SCIENCE_RECIPES = {
    'Red Science': {'Gears': 0.5, 'output': 1},
    'Green Science': {'Copper Cables': 12, 'Bricks': 4, 'output': 1},
    'Blue Science': {'Silicon': 8, 'Gen1 Chip': 4, 'output': 1},
    'Purple Science': {'Sulfur': 20, 'Gen4 Chips': 4, 'output': 1},
    'Yellow Science': {'Gen3 Chip': 2, 'Gen2 Chip': 4, 'Sulfur': 8, 'output': 1},
    'White Science': {'Satellite': 1, 'Rocket Parts': 100, 'output': 400}
}

# Recursive function to calculate resources required for a target amount of a product
def calculate_resources(target_amount, product, production_chain):
    output_per_craft = production_chain[product].get('output', 1)
    num_crafts = np.ceil(target_amount / output_per_craft)

    resources_needed = {}
    recipe = {k: v for k, v in production_chain[product].items() if k != 'output'}

    for resource, amount in recipe.items():
        total_needed = num_crafts * amount
        # Check if this resource has its own production chain
        sub_resources = (calculate_resources(total_needed, resource, production_chain)
                         if resource in production_chain else {resource: total_needed})
        # Accumulate the required resources
        for sub_resource, sub_amount in sub_resources.items():
            resources_needed[sub_resource] = resources_needed.get(sub_resource, 0) + sub_amount
    return resources_needed

# Calculate the extractor and producer requirements for a list of resources
def calculate_extractor_and_producer_requirements(resources):
    extractors = []
    producers = []

    for resource, total_amount in resources.items():
        if resource in ['Iron Ore', 'Copper Ore', 'Coal', 'Quartz']:
            extractors_needed = np.ceil(total_amount / 24.36)  # Max output per extractor
            extractors.append([resource, total_amount, extractors_needed])
        else:
            producers_needed = np.ceil(total_amount / 32)  # Max output per producer
            producers.append([resource, total_amount, producers_needed])

    # Convert to DataFrame for better display
    extractors_df = pd.DataFrame(extractors, columns=["Resource", "Total Needed", "Extractors Needed"])
    producers_df = pd.DataFrame(producers, columns=["Resource", "Total Needed", "Producers Needed"])

    return extractors_df.to_string(index=False), producers_df.to_string(index=False)

# Function to load and display an image of a resource
def load_image(resource):
    try:
        img = Image.open(f"images/{resource.lower()}.png")  # Assumes images are in 'images' folder
        img = img.resize((100, 100), Image.ANTIALIAS)
        return ImageTk.PhotoImage(img)
    except Exception as e:
        print(f"Image for {resource} not found: {e}")
        return None

# Main production calculator function using a graphical interface
def production_calculator():
    def calculate_production():
        target_product = product_var.get()
        target_amount = int(target_amount_entry.get())

        # Simulate progress bar for calculation process
        progress['value'] = 0
        root.update_idletasks()
        for i in range(100):
            time.sleep(0.02)  # Simulate some processing time
            progress['value'] += 1
            root.update_idletasks()

        # Calculate required resources and production chain
        resources = calculate_resources(target_amount, target_product, PRODUCTION_CHAIN)
        extractors_table, producers_table = calculate_extractor_and_producer_requirements(resources)

        # Display the results in a new window
        output_window = tk.Toplevel(root)
        output_window.title(f"Production Chain for {target_product}")
        output_window.configure(bg="#000000")

        # Extractors Table
        tk.Label(output_window, text="Extractors Table", bg='#00C880', fg='white', font=('Courier', 14, 'bold')).pack(pady=10)
        extractors_text = tk.Text(output_window, bg='#000000', fg='white', font=('Courier', 10), wrap='none')
        extractors_text.insert(tk.END, f"{extractors_table}\n")
        extractors_text.pack(pady=5)

        # Producers Table
        tk.Label(output_window, text="Producers Table", bg='#00C880', fg='black', font=('Courier', 14, 'bold')).pack(pady=10)
        producers_text = tk.Text(output_window, bg='#000000', fg='white', font=('Courier', 10), wrap='none')
        producers_text.insert(tk.END, f"{producers_table}\n")
        producers_text.pack(pady=5)

        # Load and display image of the selected product
        img = load_image(target_product)
        if img:
            img_label = tk.Label(output_window, image=img)
            img_label.image = img  # Keep a reference to prevent garbage collection
            img_label.pack()

    # Main window setup using ThemedTk for enhanced themes
    root = ThemedTk(theme="equilux")
    root.title("Production Calculator")
    root.configure(bg='#000000')
    root.geometry("500x600")

    # Product dropdown
    tk.Label(root, text="Select Product:", bg='#9228D5', fg='white', font=('Arial', 14, 'bold')).pack(pady=10)
    product_var = tk.StringVar(root)
    product_var.set("Steel")  # Default product
    product_dropdown = ttk.Combobox(root, textvariable=product_var, values=list(PRODUCTION_CHAIN.keys()), font=('Arial', 12))
    product_dropdown.pack(pady=10)

    # Target amount entry
    tk.Label(root, text="Enter Target Amount:", bg='#9228D5', fg='white', font=('Arial', 14, 'bold')).pack(pady=10)
    target_amount_entry = tk.Entry(root, font=('Arial', 12))
    target_amount_entry.pack(pady=10)

    # Calculate button
    tk.Button(root, text="Calculate", bg='#9228D5', fg='white', font=('Arial', 12), command=calculate_production).pack(pady=10)

    # Progress bar
    progress = ttk.Progressbar(root, orient="horizontal", length=300, mode="determinate")
    progress.pack(pady=20)

    root.mainloop()

# Run the GUI application
if __name__ == "__main__":
    production_calculator()
