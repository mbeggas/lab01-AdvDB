import os
import struct

PAGE_SIZE = 4096

def create_heap_file(file_name):
    with open(file_name, 'wb') as f:
        pass

def read_page(file_name, page_number):
    if not os.path.exists(file_name):
        raise ValueError(f"File {file_name} does not exist.")
    file_size = os.path.getsize(file_name)
    if file_size == 0:
        raise ValueError(f"File {file_name} is empty.")
    last_page_number = file_size // PAGE_SIZE - 1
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
    if not os.path.exists(file_name):
        raise ValueError(f"File {file_name} does not exist.")
    file_size = os.path.getsize(file_name)
    last_page_number = file_size // PAGE_SIZE - 1
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")
    if len(page_data) != PAGE_SIZE:
        raise ValueError(f"Data must be exactly {PAGE_SIZE} bytes long.")
    with open(file_name, 'r+b') as f:
        f.seek(page_number * PAGE_SIZE)
        f.write(page_data)

def Calculate_free_space(page_data):
    free_space_offset = int.from_bytes(page_data[4094:4096], 'big')
    slot_count = int.from_bytes(page_data[4092:4094], 'big')
    slot_table_size = slot_count * 4
    used_space = free_space_offset + slot_table_size + 4
    free_space = PAGE_SIZE - used_space
    return free_space

def insert_record_data_to_page_data(page_data, record_data):
    free_space_offset = int.from_bytes(page_data[4094:4096], 'big')
    slot_count = int.from_bytes(page_data[4092:4094], 'big')
    record_length = len(record_data)
    required_space = record_length + 4
    if Calculate_free_space(page_data) < required_space:
        raise ValueError("Not enough free space in page")
    new_free_space_offset = free_space_offset + record_length
    record_offset = free_space_offset
    page_data_bytearray = bytearray(page_data)
    page_data_bytearray[free_space_offset:free_space_offset + record_length] = record_data
    slot_entry_offset = 4092 - ((slot_count+1) * 4)
    struct.pack_into('>H', page_data_bytearray, slot_entry_offset, record_offset)
    struct.pack_into('>H', page_data_bytearray, slot_entry_offset + 2, record_length)
    slot_count += 1
    struct.pack_into('>H', page_data_bytearray, 4092, slot_count)
    struct.pack_into('>H', page_data_bytearray, 4094, new_free_space_offset)
    return bytes(page_data_bytearray)

def insert_record_to_file(file_name, record_data):
    if not os.path.exists(file_name) or os.path.getsize(file_name) == 0:
        create_heap_file(file_name)
        page_data = b'\x00' * PAGE_SIZE
        page_data_bytearray = bytearray(page_data)
        struct.pack_into('>H', page_data_bytearray, 4094, 0)
        struct.pack_into('>H', page_data_bytearray, 4092, 0)
        page_data = bytes(page_data_bytearray)
        append_page(file_name, page_data)
        page_number = 0
    else:
        file_size = os.path.getsize(file_name)
        num_pages = file_size // PAGE_SIZE
        page_number = -1
        for i in range(num_pages):
            page_data = read_page(file_name, i)
            if Calculate_free_space(page_data) >= len(record_data) + 4:
                page_number = i
                break
        if page_number == -1:
            page_data = b'\x00' * PAGE_SIZE
            page_data_bytearray = bytearray(page_data)
            struct.pack_into('>H', page_data_bytearray, 4094, 0)
            struct.pack_into('>H', page_data_bytearray, 4092, 0)
            page_data = bytes(page_data_bytearray)
            append_page(file_name, page_data)
            page_number = num_pages
    page_data = read_page(file_name, page_number)
    updated_page_data = insert_record_data_to_page_data(page_data, record_data)
    write_page(file_name, page_number, updated_page_data)

def get_record_from_page(page_data, record_id):
    slot_count = int.from_bytes(page_data[4092:4094], 'big')
    if record_id >= slot_count:
        raise ValueError("Record ID does not exist")
    slot_entry_offset = 4092 - ((record_id + 1) * 4)
    record_offset = int.from_bytes(page_data[slot_entry_offset:slot_entry_offset + 2], 'big')
    record_length = int.from_bytes(page_data[slot_entry_offset + 2:slot_entry_offset + 4], 'big')
    record_data = page_data[record_offset:record_offset + record_length]
    return record_data

def get_record_from_file(file_name, page_number, record_id):
    page_data = read_page(file_name, page_number)
    return get_record_from_page(page_data, record_id)

def get_all_record_from_page(page_data):
    slot_count = int.from_bytes(page_data[4092:4094], 'big')
    records = []
    for record_id in range(slot_count):
        records.append(get_record_from_page(page_data, record_id))
    return records

def get_all_record_from_file(file_name):
    if not os.path.exists(file_name):
        return []
    file_size = os.path.getsize(file_name)
    num_pages = file_size // PAGE_SIZE
    all_records = []
    for page_number in range(num_pages):
        page_data = read_page(file_name, page_number)
        page_records = get_all_record_from_page(page_data)
        all_records.extend(page_records)
    return all_records

def print_page_hex_dump(page_data, page_number):
    print(f"\n=== PAGE {page_number} HEX DUMP ===")
    for i in range(0, len(page_data), 16):
        hex_part = ' '.join(f'{b:02x}' for b in page_data[i:i+16])
        ascii_part = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in page_data[i:i+16])
        print(f'{i:04x}: {hex_part:<48} {ascii_part}')

def print_slot_table(page_data):
    slot_count = int.from_bytes(page_data[4092:4094], 'big')
    free_space_offset = int.from_bytes(page_data[4094:4096], 'big')
    print(f"\nSlot Table Info:")
    print(f"Slot Count: {slot_count} (0x{slot_count:04x})")
    print(f"Free Space Offset: {free_space_offset} (0x{free_space_offset:04x})")
    print(f"Slot Table Entries:")
    for i in range(slot_count):
        slot_entry_offset = 4092 - ((i + 1) * 4)
        record_offset = int.from_bytes(page_data[slot_entry_offset:slot_entry_offset + 2], 'big')
        record_length = int.from_bytes(page_data[slot_entry_offset + 2:slot_entry_offset + 4], 'big')
        print(f"  Slot {i}: Offset={record_offset} (0x{record_offset:04x}), Length={record_length} (0x{record_length:04x})")

file_name = "heap_file.bin"

print("=== CREATING EMPTY HEAP FILE ===")
create_heap_file(file_name)
print(f"Created empty file: {file_name}")

print(f"\n=== INSERTING RECORDS ===")
record1 = b'*HP'
record2 = b'*DELL'
record3 = b'*ASUS'

print(f"Record 1: {record1} (length: {len(record1)})")
print(f"Record 2: {record2} (length: {len(record2)})")
print(f"Record 3: {record3} (length: {len(record3)})")

insert_record_to_file(file_name, record1)
print("Inserted record 1")
insert_record_to_file(file_name, record2)
print("Inserted record 2")
insert_record_to_file(file_name, record3)
print("Inserted record 3")

print(f"\n=== AFTER INSERTING 3 RECORDS ===")
page0_data = read_page(file_name, 0)
print_page_hex_dump(page0_data, 0)
print_slot_table(page0_data)

free_space = Calculate_free_space(page0_data)
print(f"\nFree space in page 0: {free_space} bytes")

retrieved_record1 = get_record_from_file(file_name, 0, 0)
retrieved_record2 = get_record_from_file(file_name, 0, 1)
retrieved_record3 = get_record_from_file(file_name, 0, 2)
print(f"\nRetrieved Record 1: {retrieved_record1}")
print(f"Retrieved Record 2: {retrieved_record2}")
print(f"Retrieved Record 3: {retrieved_record3}")

all_records = get_all_record_from_file(file_name)
print(f"\nAll records in file:")
for i, record in enumerate(all_records):
    print(f"Record {i}: {record}")

