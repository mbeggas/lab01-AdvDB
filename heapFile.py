import os,struct

PAGE_SIZE = 4096

def create_heap_file(filename):
    with open(filename ,'wb') as f :
        pass

def read_page(file_name, page_number):
    """Read a specific page (4 KB) from the heap file given the page number."""    
    # Check if the file has enough pages to contain the requested page
    file_size = os.path.getsize(file_name)
    last_page_number  = file_size // PAGE_SIZE -1
    
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")

    with open(file_name, 'rb') as f:
        f.seek(page_number * PAGE_SIZE)  # Go to the start of the specified page
        page_data = f.read(PAGE_SIZE)  # Read the 4 KB page
    return page_data


def append_page(file_name, page_data):
    """Appends the provided page data to the end of the file."""
    if len(page_data) != PAGE_SIZE:
        raise ValueError(f"Page data must be exactly {PAGE_SIZE} bytes.")
    
    with open(file_name, 'ab') as f:  # Open in append-binary mode
        f.write(page_data)  # Append the page data to the end of the file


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



def Calculate_free_space(page_data):
    free_offset_space = int.from_bytes(page_data[4094:4096] , 'big')

    slot_count = int.from_bytes(page_data[4092:4094] , 'big')

    slot_table_size = slot_count * 4

    free_space = PAGE_SIZE - (slot_table_size + free_offset_space + 4)

    return free_space

def insert_record_data_to_page_data(page_data, record_data):
    free_space = Calculate_free_space(page_data)
    
    page_buffer = bytearray(page_data)
    
    free_space_offset = int.from_bytes(page_data[4094:4096] , 'big')
    slot_count = int.from_bytes(page_buffer[4092:4094], 'big')

    record_length = len(record_data)

    if (record_length + 4)> free_space:
        raise ValueError("no free space for record")
    
    page_buffer[free_space_offset:free_space_offset+record_length] = record_data

    #new slot table entry
    new_slot_position = PAGE_SIZE - 4 - ((slot_count + 1) * 4)
    struct.pack_into('>H', page_buffer, new_slot_position, free_space_offset)
    struct.pack_into('>H', page_buffer, new_slot_position + 2, record_length)

    
    # Update footer 
    new_free_space_offset = free_space_offset + record_length
    new_slot_count = slot_count + 1
    struct.pack_into('>H', page_buffer, 4092, new_slot_count)         
    struct.pack_into('>H', page_buffer, 4094, new_free_space_offset)  
    
    return bytes(page_buffer)
     

def insert_record_to_file(file_name, record_data):
    if not os.path.exists(file_name) or os.path.getsize(file_name) == 0:
        page_data = b'\x00' * PAGE_SIZE
        new_page_data = insert_record_data_to_page_data(page_data, record_data)
        append_page(file_name, new_page_data)
        return
    
    file_size = os.path.getsize(file_name)
    total_pages = file_size // PAGE_SIZE
    
    for page_number in range(total_pages):
        page_data = read_page(file_name, page_number)
        free_space = Calculate_free_space(page_data)
        
        if free_space >= (len(record_data) + 4):  
            new_page_data = insert_record_data_to_page_data(page_data, record_data) 
            write_page(file_name, page_number, new_page_data)
            return  
    
    page_data = b'\x00' * PAGE_SIZE
    new_page_data = insert_record_data_to_page_data(page_data, record_data)
    append_page(file_name, new_page_data)

def get_record_from_page(page_data, record_id):
    slot_count = int.from_bytes(page_data[4092:4094], 'big')

    if record_id >= slot_count:
        raise ValueError("Invalid record ID — out of range.")

    slot_position = PAGE_SIZE - 4 - (record_id + 1) * 4 
    record_offset = int.from_bytes(page_data[slot_position:slot_position + 2], 'big')
    record_length = int.from_bytes(page_data[slot_position + 2:slot_position + 4], 'big')

    record_data = page_data[record_offset:record_offset + record_length]
    return record_data

def get_record_from_file(file_name, page_number, record_id):
    page_data = read_page(file_name, page_number)

    record_data = get_record_from_page(page_data, record_id)

    return record_data

import struct

def get_all_record_from_page(page_data):
    records = []

    slot_count = int.from_bytes(page_data[4092:4094], 'big')

    for record_id in range(slot_count):
        slot_position = PAGE_SIZE - 4 - (record_id + 1) * 4
        record_offset = int.from_bytes(page_data[slot_position:slot_position + 2], 'big')
        record_length = int.from_bytes(page_data[slot_position + 2:slot_position + 4], 'big')

        record_data = page_data[record_offset:record_offset + record_length]
        records.append(record_data)

    return records


import os

def get_all_record_from_file(file_name):
    records = []

    file_size = os.path.getsize(file_name)
    total_pages = file_size // PAGE_SIZE

    for page_number in range(total_pages):
        page_data = read_page(file_name, page_number)
        page_records = get_all_record_from_page(page_data)
        records.extend(page_records)


    return records


file_name = 'heap.dat'
# create_heap_file(file_name)
# print("Heap file created.")

insert_record_to_file(file_name , b"wewee")
print("Inserted")


r = get_record_from_file(file_name, 0, 0)
print("record 0 from page 0" , r)

page_data = read_page(file_name, 0)
page_records = get_all_record_from_page(page_data)

print("All records in page 0:")
for i in page_records:
    print(i)
