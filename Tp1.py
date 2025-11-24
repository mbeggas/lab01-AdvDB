import os
import struct

# -------------------------
# Global
# -------------------------
PAGE_SIZE = 4096  

# -------------------------
# Part 1: Given functions for setting up the heap file
# -------------------------

def create_heap_file(file_name_reselt):
    with open(file_name_reselt, 'wb') as f:
        pass  

def read_page(file_name, page_number):
    file_size = os.path.getsize(file_name)
    last_page_number  = file_size // PAGE_SIZE -1
    
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")

    with open(file_name, 'rb') as f:
        f.seek(page_number * PAGE_SIZE)  
        page_data = f.read(PAGE_SIZE)  
    return page_data


def append_page(file_name, page_data):
    if len(page_data) != PAGE_SIZE:
        raise ValueError(f"Page data must be exactly {PAGE_SIZE} bytes.")
    
    with open(file_name, 'ab') as f:  
        f.write(page_data)  

def write_page(file_name, page_number, page_data):
    file_size = os.path.getsize(file_name)
    last_page_number  = file_size // PAGE_SIZE -1
    
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")
    if len(page_data) != PAGE_SIZE:
        raise ValueError(f"Data must be exactly {PAGE_SIZE} bytes long.")
    
    with open(file_name, 'r+b') as f:  
        f.seek(page_number * PAGE_SIZE)  
        f.write(page_data)  


# -------------------------
# Part 2: Bytes manipulation examples & helpers
# -------------------------

def new_empty_page_bytes():
    buf = bytearray(PAGE_SIZE)  
    struct.pack_into('>H', buf, 4092, 0)  
    struct.pack_into('>H', buf, 4094, 0)  
    return bytes(buf)


def read_footer(page_data):
    slot_count = struct.unpack('>H', page_data[4092:4094])[0]
    free_space_offset = struct.unpack('>H', page_data[4094:4096])[0]
    return slot_count, free_space_offset


def slot_entry_pos(slot_index):
    return PAGE_SIZE - 4 - (slot_index + 1) * 4


# -------------------------
# Part 3: Lab directives - required functions
# -------------------------
def Calculate_free_space(page_data):
    if len(page_data) != PAGE_SIZE:
        raise ValueError("page_data length must be PAGE_SIZE.")
    slot_count, free_space_offset = read_footer(page_data)
    slot_table_and_footer = slot_count * 4 + 4
    used = free_space_offset + slot_table_and_footer
    free_space = PAGE_SIZE - used
    return free_space

def insert_record_data_to_page_data(page_data, record_data):

    if not isinstance(record_data, (bytes, bytearray)):
        raise TypeError("record_data must be bytes or bytearray.")

    if len(page_data) != PAGE_SIZE:
        raise ValueError("page_data length must be PAGE_SIZE.")

    slot_count, free_space_offset = read_footer(page_data)
    record_len = len(record_data)

    slot_table_and_footer = slot_count * 4 + 4
    free_space = PAGE_SIZE - (free_space_offset + slot_table_and_footer)

    if record_len + 4 > free_space:
        raise ValueError("Not enough space in this page to insert the record.")

    buf = bytearray(page_data)

    if record_len > 0:
        fmt = f'{record_len}B'
        struct.pack_into(fmt, buf, free_space_offset, *record_data)

    new_slot_index = slot_count  
    pos = slot_entry_pos(new_slot_index)
    struct.pack_into('>H', buf, pos, free_space_offset)
    struct.pack_into('>H', buf, pos + 2, record_len)

    new_free_space_offset = free_space_offset + record_len
    new_slot_count = slot_count + 1
    struct.pack_into('>H', buf, 4094, new_free_space_offset)
    struct.pack_into('>H', buf, 4092, new_slot_count)

    return bytes(buf)

def insert_record_to_file(file_name, record_data):
    if not isinstance(record_data, (bytes, bytearray)):
        raise TypeError("record_data must be bytes or bytearray.")

    if not os.path.exists(file_name):
        create_heap_file(file_name)
    file_size = os.path.getsize(file_name)
    num_pages = file_size // PAGE_SIZE

    for page_no in range(num_pages):
        page = read_page(file_name, page_no)
        try:
            updated_page = insert_record_data_to_page_data(page, record_data)
            old_slot_count, _ = read_footer(page)
            write_page(file_name, page_no, updated_page)
            return page_no, old_slot_count  
        except ValueError:
            continue  

    new_page = new_empty_page_bytes()
    updated_page = insert_record_data_to_page_data(new_page, record_data)
    append_page(file_name, updated_page)
    return num_pages, 0 


def get_record_from_page(page_data, record_id):
    slot_count = int.from_bytes(page_data[4092:4094], 'big')
    if record_id >= slot_count:
        raise ValueError("Invalid record ID")

    slot_offset = 4096 - 4 - (record_id + 1) * 4
    record_offset = int.from_bytes(page_data[slot_offset:slot_offset + 2], 'big')
    record_length = int.from_bytes(page_data[slot_offset + 2:slot_offset + 4], 'big')

    return page_data[record_offset:record_offset + record_length]


def get_all_record_from_file(file_name):

    if not os.path.exists(file_name):
        return []
    file_size = os.path.getsize(file_name)
    num_pages = file_size // PAGE_SIZE
    all_records = []
    for p in range(num_pages):
        page = read_page(file_name, p)
        slot_count, _ = read_footer(page)
        for i in range(slot_count):
            rec = get_record_from_page(page, i)
            all_records.append((p, i, rec))
    return all_records


# -------------------------
# Example usage & Arabic explanations
# -------------------------
if __name__ == "__main__":
    fname = "heapfile.dat"

    create_heap_file(fname)
    print("Created empty heap file:", fname)

    r1 = b'HELLO'            
    r2 = b'Welcome!!'        
    r3 = b'AyoubZekri'    

    p1, s1 = insert_record_to_file(fname, r1)
    print(f"Inserted r1 at page {p1}, slot {s1}")

    p2, s2 = insert_record_to_file(fname, r2)
    print(f"Inserted r2 at page {p2}, slot {s2}")

    p3, s3 = insert_record_to_file(fname, r3)
    print(f"Inserted r3 at page {p3}, slot {s3}")

    page = read_page(fname, p1)
    rec = get_record_from_page(page, s1)
    print("Read record:", rec)

    all_recs = get_all_record_from_file(fname)
    print("All records (page,slot,bytes):")
    for page_no, slot_id, data in all_recs:
        print(f" page {page_no} slot {slot_id} -> {data}")

    first_page = read_page(fname, 0)
    free = Calculate_free_space(first_page)
    print("Free space in page 0 (bytes):", free)
