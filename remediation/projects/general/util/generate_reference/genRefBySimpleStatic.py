import os
import sys
import json

DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(DIR)
UTIL_DIR = os.path.join(ROOT_DIR, 'util')
DATA_SUPPORT_DIR = os.path.join(ROOT_DIR, 'data_support')
DATA_REF_DIR = os.path.join(ROOT_DIR, 'data_ref')
if not os.path.isdir(DATA_REF_DIR):
    os.mkdir(DATA_REF_DIR)

sys.path.insert(0, UTIL_DIR)


d_par = {}
d_par["_em_3d_reconstruction.num_particles"] = "1"
d_par["_em_image_recording.num_real_images"] = "35"
d_par["_em_entity_assembly.entity_id_list"] = "?"
d_par["_em_map.contour_level"] = "1"
d_par["_em_3d_reconstruction.resolution_method"] = "FSC 0.5 CUT-OFF"
d_par["_em_3d_reconstruction.details"] = "The resolution was measured using FSC curves from two half-maps reconstructed with even and odd tilt angles at FSC=0.5"


def main():
    filename_list = ""
    filename_json = ""
    
    filepath_list = os.path.join(DATA_SUPPORT_DIR, filename_list)
    filepath_json = os.path.join(DATA_REF_DIR, filename_json)
    
    with open(filepath_list) as file:
        l_id = file.read().splitlines()
    
    d_par_by_id = {}
    for id in l_id:
        d_par_by_id[id] = d_par
    
    with open(filepath_json, 'w') as file:
        json.dump(d_par_by_id, file, indent=2)


if __name__ == "__main__":
    main()
