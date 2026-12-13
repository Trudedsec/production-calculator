
#extractors functions 
#======================================================
# B_total is total # of required buildings for each ingredients qty in list  

# def Engine(self, user_Rate=None, system_Rate=None):
#     results = {}
#     for ingredient, qty in self.Resource_List:
#         if user_Rate is not None:
#             B_total = qty / user_Rate
#         elif system_Rate is not None:
#             B_total = qty / system_Rate
#         else:
#             raise ValueError("Either user_Rate or system_Rate must be provided.")
#         results[ingredient] = (B_total) rate must be rounded for any remainder  
#     return results