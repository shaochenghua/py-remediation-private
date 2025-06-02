import csv
def readCsvByKey(filepath, key_col, sep="\t", header=True):
    l_ = []
    d_ = {}
    try:
        f = open(filepath)
        file = csv.reader(f, delimiter=sep)
    except IOError as msg:
        print(msg)
    else:
        if header:
            l_header = next(file, None)
            if key_col in l_header:
                for l_line in file:
                    d_line = {}
                    for (item, value) in zip(l_header, l_line):
                        d_line[item] = value
                    ## print d_line
                    key = d_line[key_col]
                    if key.strip():
                        l_.append(key.strip())
                        d_[key.strip()] = d_line
        elif type(key_col) == int:
            l_header = []
            for l_line in file:
                try:
                    key = l_line[key_col]
                    if key.strip():
                        l_.append(key)
                        d_[key] = l_line
                except IndexError as msg:
                    print(msg)
        return (l_,d_,l_header)
    finally:
        f.close()
        
def readCsvByKeys(filepath, l_key_cols, sep="\t", header=True):
    l_ = []
    d_ = {}
    try:
        f = open(filepath)
        file =csv.reader(f, delimiter=sep)
    except IOError as msg:
        print(msg)
    else:
        if header:
            l_header = next(file, None)
            for each in l_key_cols:
                if each not in l_header:
                    return ([], {},[])
            for l_line in file:
                d_line = {}
                for (item, value) in zip(l_header, l_line):
                    d_line[item] = value
                l_keys = []
                for each in l_key_cols:
                    l_keys.append(d_line[each])
                t_keys = tuple(l_keys)
                l_.append(t_keys)
                d_[t_keys] = d_line
        elif type(l_key_cols[0]) == int:
            l_header = []
            for l_line in file:
                try:
                    l_keys = []
                    for each in l_key_cols:
                        l_keys.append(l_line[each])
                    t_keys = tuple(l_keys)
                    l_.append(t_keys)
                    d_[t_keys] = l_line
                except IndexError as msg:
                    return ([], {}, [])
        return (l_,d_,l_header)
    finally:
        f.close()

def readCsvByCol(filepath, sep="\t", header=True):
    d_column = {}
    f = open(filepath)
    file = csv.reader(f, delimiter=sep)
    if header:
        l_header = next(file, None)
        for header in l_header:
            d_column[header.strip()] = []
        for l_line in file:
            for (key, value) in zip(l_header, l_line):
                d_column[key].append(value)
    else:
        l_header = []
        line = file.readline()
        l_line = line.strip("\n").split(sep)
        for i in range(len(l_line)):
            d_column[i] = []
        file.seek(0,0)
        for l_line in file:
            for i in range(len(l_line)):
                key = i
                value = l_line[i]
                d_column[key].append(value)
    f.close()
    nrows = len(d_column.values()[0])
    return (d_column,nrows,l_header)

def readCsvByRow(filepath, sep="\t", header=True):
    d_rows = {}
    file = open(filepath)
    if header:
        l_header = file.readline().strip("\n").split(sep)
        for header in l_header:
            d_rows[header.strip()] = []
        for line in file:
            l_line = line.strip("\n").split(sep)
            for i in range(len(l_header)):
                key = l_header[i].strip()
                value = l_line[i]
                d_rows[key].append(value)
    else:
        l_header = []
        line = file.readline()
        l_line = line.strip("\n").split(sep)
        for i in range(len(l_line)):
            d_rows[i] = []
        file.seek(0,0)
        for line in file:
            l_line = line.strip("\n").split(sep)
            for i in range(len(l_header)):
                key = i
                value = l_line[i]
                d_rows[i].append(value)
    file.close()
    nrows = len(d_rows.values()[0])
    return (d_rows,nrows,l_header)

def getRow(d_rows, keyName, keyVal):
    l_keys = d_rows[keyName]
    if keyVal not in l_keys:
        return {}
    index_row = l_keys.index(keyVal)
    d_row = {}
    for header in d_rows.keys():
        d_row[header] = d_rows[header][index_row]
    return d_row

def getCol():
    pass

def getHeader(filepath, sep="\t"):
    file = open(filepath)
    l_header = file.readline().strip().split(sep)
    file.close()
    return l_header

def main():
    pass
    
if __name__ == "__main__":
    main()
