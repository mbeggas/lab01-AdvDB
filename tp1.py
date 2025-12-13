"""
heapfile.py
Full implementation for Lab 01: simple heap-file system.
Page layout (PAGE_SIZE = 4096):
  - Bytes 0 .. free_space_offset-1 : record area (records packed from the start)
  - Slot table: immediately before the footer, each slot is 4 bytes:
        [2 bytes: record_offset][2 bytes: record_length]  (big-endian)
    Slot table grows backwards from the end of the page.
  - Footer (last 4 bytes):
        bytes PAGE_SIZE-4 .. PAGE_SIZE-3 : slot_count (2 bytes, big-endian)
        bytes PAGE_SIZE-2 .. PAGE_SIZE-1 : free_space_offset (2 bytes, big-endian)
This matches the README example where:
  bytes 4092-4093 contain the slot count,
  bytes 4094-4095 contain the free-space offset. See README for details.
  (All multi-byte values use big-endian unsigned short format.)
"""

import os
import struct
from typing import Tuple, List

PAGE_SIZE = 4096
FOOTER_SIZE = 4
SLOT_ENTRY_SIZE = 4  # 2 bytes offset + 2 bytes length
UINT16_FMT = ">H"    # big-endian unsigned short (2 bytes)


# -----------------------
# Low-level page helpers
# -----------------------
def _read_footer(page: bytes) -> Tuple[int, int]:
    """
    Return (slot_count, free_space_offset)
    slot_count: number of slot table entries (0..)
    free_space_offset: offset (from page start) where next record bytes may be written
    """
    if len(page) != PAGE_SIZE:
        raise ValueError("page must be exactly PAGE_SIZE bytes")
    slot_count = struct.unpack(UINT16_FMT, page[PAGE_SIZE - FOOTER_SIZE : PAGE_SIZE - 2])[0]
    free_space_offset = struct.unpack(UINT16_FMT, page[PAGE_SIZE - 2 : PAGE_SIZE])[0]
    return slot_count, free_space_offset


def _write_footer(page: bytearray, slot_count: int, free_space_offset: int) -> None:
    page[PAGE_SIZE - FOOTER_SIZE : PAGE_SIZE - 2] = struct.pack(UINT16_FMT, slot_count)
    page[PAGE_SIZE - 2 : PAGE_SIZE] = struct.pack(UINT16_FMT, free_space_offset)


def _slot_position(slot_index: int, slot_count: int) -> int:
    """
    Compute the starting byte index of the given slot_index within page bytes.
    Slots are stored consecutively immediately before the footer, in increasing slot index order.
    slot_index in [0, slot_count-1]
    """
    # The slot table starts at: PAGE_SIZE - FOOTER_SIZE - slot_count * SLOT_ENTRY_SIZE
    slot_table_start = PAGE_SIZE - FOOTER_SIZE - slot_count * SLOT_ENTRY_SIZE
    return slot_table_start + slot_index * SLOT_ENTRY_SIZE


def _read_slot(page: bytes, slot_index: int, slot_count: int) -> Tuple[int, int]:
    """
    Return (offset, length) for the given slot_index.
    """
    if slot_index < 0 or slot_index >= slot_count:
        raise IndexError("slot_index out of range")
    pos = _slot_position(slot_index, slot_count)
    offset = struct.unpack(UINT16_FMT, page[pos:pos+2])[0]
    length = struct.unpack(UINT16_FMT, page[pos+2:pos+4])[0]
    return offset, length


def _write_slot(page: bytearray, slot_index: int, slot_count: int, offset: int, length: int) -> None:
    pos = _slot_position(slot_index, slot_count + 1)  # when adding new slot, slot_count increases by 1
    # Note: When adding a new slot, slot_count used to compute where the new slot will be placed
    # is the new slot_count (old+1). For updating existing slots, caller should use slot_count unchanged.
    page[pos:pos+2] = struct.pack(UINT16_FMT, offset)
    page[pos+2:pos+4] = struct.pack(UINT16_FMT, length)


def initialize_empty_page() -> bytes:
    """
    Create a fresh empty page with slot_count = 0 and free_space_offset = 0.
    """
    page = bytearray(PAGE_SIZE)
    _write_footer(page, slot_count=0, free_space_offset=0)
    return bytes(page)


# -----------------------
# File operations
# -----------------------
def create_heap_file(file_name: str) -> None:
    """
    Create an empty heap file with one initialized page.
    """
    with open(file_name, "wb") as f:
        f.write(initialize_empty_page())


def read_page(file_name: str, page_number: int) -> bytes:
    """
    Read a page by page_number (0-based).
    """
    if not os.path.exists(file_name):
        raise FileNotFoundError(file_name)
    file_size = os.path.getsize(file_name)
    last_page_number = file_size // PAGE_SIZE - 1
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")
    with open(file_name, "rb") as f:
        f.seek(page_number * PAGE_SIZE)
        data = f.read(PAGE_SIZE)
    if len(data) != PAGE_SIZE:
        raise IOError("Failed to read full page")
    return data


def write_page(file_name: str, page_number: int, page_data: bytes) -> None:
    """
    Overwrite the specified page with page_data (must be PAGE_SIZE bytes).
    """
    if len(page_data) != PAGE_SIZE:
        raise ValueError("page_data must be exactly PAGE_SIZE bytes")
    if not os.path.exists(file_name):
        raise FileNotFoundError(file_name)
    file_size = os.path.getsize(file_name)
    last_page_number = file_size // PAGE_SIZE - 1
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")
    with open(file_name, "r+b") as f:
        f.seek(page_number * PAGE_SIZE)
        f.write(page_data)


def append_page(file_name: str, page_data: bytes) -> None:
    """
    Append a page to the end of the file.
    """
    if len(page_data) != PAGE_SIZE:
        raise ValueError("page_data must be exactly PAGE_SIZE bytes")
    with open(file_name, "ab") as f:
        f.write(page_data)


# -----------------------
# Core heap operations
# -----------------------
def free_space_in_page(page_data: bytes) -> int:
    """
    Compute and return the number of free bytes available in page for record data + at least one slot entry.
    This function returns the raw bytes between the free-space offset and the start-of-slot-table.
    """
    slot_count, free_space_offset = _read_footer(page_data)
    slot_table_start = PAGE_SIZE - FOOTER_SIZE - slot_count * SLOT_ENTRY_SIZE
    return slot_table_start - free_space_offset


def insert_record_into_page(page_data: bytes, record: bytes) -> Tuple[bytes, int]:
    """
    Insert record bytes into an in-memory page (bytes -> return new page bytes, slot_index).
    If not enough space for (record + new slot entry) raises ValueError.
    Returns (new_page_data, slot_index) where slot_index is the slot number of the inserted record.
    """
    if len(page_data) != PAGE_SIZE:
        raise ValueError("page_data must be exactly PAGE_SIZE bytes")

    slot_count, free_space_offset = _read_footer(page_data)
    available = free_space_in_page(page_data)

    needed = len(record) + SLOT_ENTRY_SIZE  # record bytes must fit and a slot entry must be inserted
    if available < needed:
        raise ValueError("Not enough space in page to insert record")

    # write record bytes at free_space_offset
    page = bytearray(page_data)  # mutable copy
    record_offset = free_space_offset
    page[record_offset : record_offset + len(record)] = record

    # add slot entry at the next slot position (we compute position using new slot_count)
    new_slot_index = slot_count  # next index
    # Write the slot: note _write_slot expects slot_count param equal to the new total slot_count
    _write_slot(page, new_slot_index, slot_count, record_offset, len(record))

    # update footer: new slot_count and updated free_space_offset
    new_slot_count = slot_count + 1
    new_free_space_offset = free_space_offset + len(record)
    _write_footer(page, new_slot_count, new_free_space_offset)

    return bytes(page), new_slot_index


def get_record_from_page(page_data: bytes, slot_index: int) -> bytes:
    """
    Retrieve the record bytes for given slot_index from the provided page_data.
    """
    slot_count, _ = _read_footer(page_data)
    offset, length = _read_slot(page_data, slot_index, slot_count)
    return page_data[offset : offset + length]


def get_all_records_from_page(page_data: bytes) -> List[bytes]:
    """
    Return list of all records (in slot index order) from a page.
    """
    slot_count, _ = _read_footer(page_data)
    records = []
    for i in range(slot_count):
        records.append(get_record_from_page(page_data, i))
    return records


def insert_record(file_name: str, record: bytes) -> Tuple[int, int]:
    """
    Insert record into the heap file:
      - find first page with enough space
      - if none, append a new page and insert there
    Returns (page_number, slot_index).
    """
    # ensure file exists, else create one
    if not os.path.exists(file_name) or os.path.getsize(file_name) == 0:
        create_heap_file(file_name)

    file_size = os.path.getsize(file_name)
    num_pages = file_size // PAGE_SIZE

    # try each page
    for pnum in range(num_pages):
        page = read_page(file_name, pnum)
        try:
            new_page, slot_idx = insert_record_into_page(page, record)
            write_page(file_name, pnum, new_page)
            return pnum, slot_idx
        except ValueError:
            # not enough space in this page, try next
            continue

    # none had space: append new page and insert there
    new_page = bytearray(initialize_empty_page())
    new_page_bytes, slot_idx = insert_record_into_page(bytes(new_page), record)
    append_page(file_name, new_page_bytes)
    return num_pages, slot_idx  # inserted into new last page


def get_all_records(file_name: str) -> List[Tuple[int, int, bytes]]:
    """
    Return a list of tuples (page_number, slot_index, record_bytes) for every record in the file.
    """
    if not os.path.exists(file_name):
        return []
    file_size = os.path.getsize(file_name)
    if file_size == 0:
        return []
    num_pages = file_size // PAGE_SIZE
    results = []
    for pnum in range(num_pages):
        page = read_page(file_name, pnum)
        slot_count, _ = _read_footer(page)
        for si in range(slot_count):
            record = get_record_from_page(page, si)
            results.append((pnum, si, record))
    return results


# -----------------------
# Utility / pretty-print
# -----------------------
def page_info(page_data: bytes) -> str:
    slot_count, free_space_offset = _read_footer(page_data)
    return f"slots={slot_count} free_offset={free_space_offset} free_space_bytes={free_space_in_page(page_data)}"


if __name__ == "__main__":
    # Quick demo / self-test
    fname = "demo_heapfile.bin"
    if os.path.exists(fname):
        os.remove(fname)
    create_heap_file(fname)
    print("Created heap file with one empty page.")
    pagesize = PAGE_SIZE
    p0 = read_page(fname, 0)
    print("Page 0 info:", page_info(p0))

    # Insert small records
    for i in range(1, 6):
        rec = f"rec{i}".encode("ascii")
        pnum, slot = insert_record(fname, rec)
        print(f"Inserted {rec} -> page {pnum} slot {slot}")

    all_recs = get_all_records(fname)
    print("All records in file:")
    for (pnum, slot, rec) in all_recs:
        print(f" page {pnum} slot {slot} -> {rec}")