# SOEM のソースの場所を渡してビルドする。
#   cmake -B build -DSOEM_DIR=/path/to/SOEM && cmake --build build
cmake_minimum_required(VERSION 3.22)
project(ecat_diag C)

set(SOEM_DIR "" CACHE PATH "SOEM 2.0 のソースのフォルダー")
if(NOT EXISTS "${SOEM_DIR}/CMakeLists.txt")
  message(FATAL_ERROR "-DSOEM_DIR=<SOEM のフォルダー> を指定する")
endif()
add_subdirectory("${SOEM_DIR}" soem EXCLUDE_FROM_ALL)

add_executable(ecat_diag ecat_diag.c)
target_link_libraries(ecat_diag soem)
