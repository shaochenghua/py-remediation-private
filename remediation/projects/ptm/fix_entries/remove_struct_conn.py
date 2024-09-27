"""Script to remove struct_conn records

Processing steps:

- Open CSV file with links that need removal.
- Open CSV file containing entries that need processing.
- Filer for entries that need links to be removed.
- For each entry:
    - Create a mmcifHandling object with the respective dep_id.
    - Get file path for the latest file in archive and parse the file.
    - Process the entry by removing links if necessary.
    - Save new mmCIF to output path.
    - Update log.
- Print the log file
"""

from wwpdb.scripts import mmCIF_handling
import pandas as pd


class LogFile():
    """Class for capturing log information"""

    def __init__(self, entries_df):

        # copy of the main entries data frame
        self.log_df = entries_df.copy()

        # add columns for log details
        self.log_df['modified_entry'] = '?'

        self.log_df['details'] = '?'

    def add_log(self, entry_index, details):
        """Add log info to data frame

        Args:
            entry_index (int): Entry row index in the data frame
            details (str): Log details.

        Returns:
            None
        """

        if details == 'No links removed':

            self.log_df.at[entry_index, 'modified_entry'] = 'N'
            self.log_df.at[entry_index, 'details'] = details

        else:
            self.log_df.at[entry_index, 'modified_entry'] = 'Y'
            self.log_df.at[entry_index, 'details'] = details

    def print_log(self):
        """Print save log data to CSV file.

        Returns:
            none
        """
        # Create a data frame with required columns
        out_df = self.log_df[['entry_id', 'dep_id', 'process_site',
                              'status_code', 'modified_entry', 'details']].copy()

        # save file
        out_df.to_csv('log.csv')


def find_struct_conn_rows(cif, link_list):
    """Find rows that match link in struct_conn category.

    Args:
        cif (mmcifHandling instance): mmCif file where link will be search.
        link_list (Tuple): List of links as sets: [{(CCD1, CCD1_atom), (CCD2, CCD2_atom)},....]

    Returns:
        rows (List): List of row indices where the link was found.
    """
 
    # List of row indices
    rows = []

    # struct_conn category
    cat = cif.get_category_list_of_dictionaries('struct_conn')

    # Scan each row in struct_conn to find atom pair
    for index, row in enumerate(cat):

        # Check if covelent bond
        if row['conn_type_id'] == 'covale':

            ccd1 = row['ptnr1_label_comp_id'] 
            ccd1_atom = row['ptnr1_label_atom_id']

            ccd2 = row['ptnr2_label_comp_id']
            ccd2_atom = row['ptnr2_label_atom_id']

            # Create atom pair set   
            link = {(ccd1, ccd1_atom), (ccd2, ccd2_atom)}

            # check if atom_pair is the same as the found one.
            if link in link_list:
                
                rows.append(index)

    return rows


def remove_rows(cif, category, row_indices):
    """Removes rows in category based on row indices.

    Args:
        cif (mmcifHandling): mmCif file where atom pair will be searched.
        category (str): Category name.
        row_indices (list): Sorted list of row indices to be removed (from low to high).

    Returns:
        None
    """

    for index, row in enumerate(row_indices):
        
        # Updates row index so it matches the target row after removing more than one row.
        row_updated = row - index

        cif.remove_row(category, row=row_updated)


def get_file_links(links_file):
    """Get models and links to remove defined in a CSV file.

    Args:
        links_file (str): CSV file with links that need removing.

    Returns:
        data (tuple): Tuple with links to be removed as atom pairs in a set ({(CCD1, CCD1_atom), (CCD2, CCD2_atom)}...).
    """

    # Read data files as data frame
    df = pd.read_csv(links_file)
    
    data = []
    
    for index in range(len(df)):
 
        # Get row data as series
        series = df.iloc[index] 
    
        ccd1 = series['res_ccd_id']
        ccd1_atom = series['res_atom_id']

        ccd2 = series['mod_ccd_id']
        ccd2_atom = series['mod_atom_id']

        link = {(ccd1, ccd1_atom), (ccd2, ccd2_atom)}

        data.append(link)

    return tuple(data)

    
def add_skip_loop(cif):
    """Add skip loop for link task name.

    Args:
        cif (mmcifHandling): mmCif file where skip loop will be added.
    
    Returns:
        log (str): Log string indicating skip loop status.
    """

    # Skip loop info
    skip_loop_dict = {'items': ['task_name', 'status'], 'values': [['link', 'skip']]}

    # get data processing status category
    cat = cif.get_category_list_of_dictionaries('pdbx_data_processing_status')

    if cat == []:      # if empty, add new category

        cif.add_new_category('pdbx_data_processing_status', skip_loop_dict)

        log = 'pdbx_data_processing_status category added with skip loop'
       
    else:             # Check if link task name exist, add data to category if not present

        tasks_list = cif.get_cat_item_values('pdbx_data_processing_status', 'task_name')

        if 'link' not in tasks_list:

            cif.add_data_to_category({'pdbx_data_processing_status': skip_loop_dict})
        
            log = 'Skip loop added to pdbx_data_processing_status category'

        else:

            log = 'Skip loop already present in pdbx_data_processing_status category'

    return log


def update_entry(cif, link_list, output_path):  # script 2
    """Remove links from entry and updates Cif file.

    Method that looks for links to be removed in the CIF file.
    It will remove the whole struct_conn category if all links 
    are removed. CIF file will be update to include a skip loop
    for links if not present. Modified file will be written.    

    Args:
        cif (mmcifHandling): mmCif file that need links to be removed.
        link_list (tuple): Tuple with links to be removed as atom pairs in a set ({(CCD1, CCD1_atom), (CCD2, CCD2_atom)}...)
        output_path (str): Path where new CIF file will be written.

    Returns:
        log (str): Log string indicating changes to the file.
    """

    log = ''

    # Get row indices where link is found
    rows = find_struct_conn_rows(cif, link_list)

    # get struct_conn category row dictionaries
    cat = cif.get_category_list_of_dictionaries('struct_conn')

    # Keep track if any link was removed
    links_removed = False

    # check how many links need to be removed from total in struct_conn
    if len(rows) == 0:

        log += 'No links removed'
        return log

    elif len(rows) == len(cat):

        cif.remove_category('struct_conn')    # remove whole category if all links need removing
            
        log += 'struct_conn category removed - '

        links_removed = True

    else:

        remove_rows(cif, 'struct_conn', rows)  # remove only partial number of links

        log += '{} links removed from struct_conn - '.format(len(rows))

        links_removed = True

    # Add skip loop if needed

    if links_removed:

        log += add_skip_loop(cif)

    cif.set_output_mmcif(output_path)

    cif.write_mmcif() 

    return log


def main(links_csv_path='', entries_csv_path='', entries_output_path=''):  # Scrip 3
    """Process PDB entries to remove links.

    Method that will process all entry files that need links removed.
   
    Args:
        links_csv_path (str): Path to CSV file containing links that need removing.
        entries_csv_path (str): Path to CSV file with PDB entries that need links to be removed.
        entries_output_path (str): Path where new CIF file will be written.

    Returns:
        None
    """

    # Get links to be removed
    links_list = get_file_links(links_csv_path)

    # Get data frame for entries
    ptm_remediation_df = pd.read_csv(entries_csv_path)

    # Filter for entries that need struct_conn to be removed
    entries_df = ptm_remediation_df.loc[(ptm_remediation_df['has_struct_conns_likely_to_remove'] == 'Y')]

    # Create log file
    log_file = LogFile(entries_df)

    for index in range(len(entries_df.index)):
        
        # Get row data as series
        series = entries_df.iloc[index]

        # Get PBB code and dep_id
        dep_id = series['dep_id']

        pdb_code = series['entry_id']

        pdb_code = pdb_code.lower()

        # Create cif object
        cif = mmCIF_handling.mmcifHandling(depID=dep_id)

        latest_file_path = cif.get_latest_model()

        cif.set_input_mmcif(latest_file_path)

        cif.parse_mmcif()

        # Create output path for updated cif file
        entry_output_path = f'{entries_output_path}/{pdb_code}.cif'

        # Performe entry update
        log = update_entry(cif, links_list, entry_output_path)

        # add log information to log file
        log_file.add_log(index, log)

    # Output updated log file
    log_file.print_log()

        
#####################################################################################

if __name__ == '__main__':
    main(links_csv_path='Links_to_remove.csv',
         entries_csv_path='ptm_remediation_list_of_affected_rel_entries_test.csv',
         entries_output_path='./output3')
