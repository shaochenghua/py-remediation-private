"""Creates the lists of CCD files affected"""

import os


def run():

    output_file = "data/cvs_to_commit_file_lists/ccd_list_to_commit.txt"

    ccd_ids_to_update = [
        file.split(".")[0]
        for file in os.listdir("data/updated_ccd_files")
        if file.endswith(".cif")
    ]
    ccd_ids_to_update = sorted(list(set(ccd_ids_to_update)))

    with open(output_file, "w") as file:
        for item in ccd_ids_to_update:
            file.write(item + "\n")


if __name__ == "__main__":
    run()
