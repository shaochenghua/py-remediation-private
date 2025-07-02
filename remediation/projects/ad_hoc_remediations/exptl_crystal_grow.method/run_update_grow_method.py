#!/usr/bin/env python3
import logging
import sys
import os
import argparse

logger = logging.getLogger()

from wwpdb.scripts import mmCIF_handling as mmCIF_handling
# import run_annotation_processes as run_annotation_process
from wwpdb.scripts.database_handling import database_handling


def run_process(depid, set_value, check_text=None):
    ch = mmCIF_handling.mmcifHandling(depID=depid)
    # working_path = ch.working_path
    working_cif = ch.copy_latest_model_to_working()
    ch.mmcif = working_cif
    mmcif = ch.parse_mmcif()
    category = 'exptl_crystal_grow'
    item_to_set = 'method'
    write = False

    logging.info('checking for "{}"'.format(check_text))
    if mmcif:
        grow_method_details = ch.get_cat_item_values(category=category, item='pdbx_details')
        logging.debug('exiting values: {}'.format(grow_method_details))
        if grow_method_details:
            for row, value in enumerate(grow_method_details):
                logging.debug('{}: "{}"'.format(row, value))
                to_check = True
                if check_text:
                    if not check_text.upper() in value:
                        to_check = False
                if to_check:
                    existing_value = ch.get_cat_item_value(category=category, item=item_to_set, row=row)
                    logging.debug('existing value: {}'.format(existing_value))
                    if existing_value in ['?', '.', '']:
                        ch.set_item(category=category, item=item_to_set, value=set_value)
                        logging.info('setting {}.{} to {}'.format(category, item_to_set, set_value))
                        write = True

        if write:
            ch.write_mmcif()
            ch.copy_output_to_next_model()
            return True
    else:
        logging.error('unable to parse the mmcif file')
    return False


def main(text_to_set, text_to_search_for, entry_list=None, entry_file=None):
    depids = []
    entries = []
    result_list = list()
    worked_depids = list()
    if entry_list:
        entries = entry_list.split(',')
    elif entry_file:
        if os.path.exists(entry_file):
            with open(entry_file) as inFile:
                for l in inFile:
                    entries.append(l.strip())
        else:
            logging.error('file: %s not found' % entry_file)
    logging.info(','.join(entries))
    logging.info(len(entries))

    for entry in entries:
        if not entry.startswith('D_'):
            depid = database_handling().get_depID(pdbid=entry)
            if depid:
                depids.append(depid)
        else:
            depids.append(entry)

    for entry in depids:
        worked = run_process(depid=entry, check_text=text_to_search_for, set_value=text_to_set)
        result_text = '{} updated {}'.format(entry, worked)
        # logging.info(result_text)
        result_list.append(result_text)
        if worked:
            worked_depids.append(entry)
    for row in result_list:
        print(row)
    print('\nWorked entries\n')
    print(','.join(worked_depids))


if '__main__' in __name__:
    parser = argparse.ArgumentParser()
    parser.add_argument('-d', '--debug', help='debugging', action='store_const', dest='loglevel', const=logging.DEBUG,
                        default=logging.INFO)
    parser.add_argument('--entry_list', help='list of entries in comma separated list', type=str)
    parser.add_argument('--entry_file', help='entries from file', type=str)
    parser.add_argument('--text_to_set', help='Text to set as the new value in the mmCIF', type=str, required=True)
    parser.add_argument('--text_to_search_for', help='Text to search for in exptl_crystal_grow.details', type=str)

    args = parser.parse_args()
    logger.setLevel(args.loglevel)

    if not sys.argv[1:]:
        parser.print_help()
        exit()

    main(text_to_set=args.text_to_set, text_to_search_for=args.text_to_search_for,
         entry_list=args.entry_list, entry_file=args.entry_file)
