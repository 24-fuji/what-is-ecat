#   cmake -B build -DCMAKE_PREFIX_PATH=/usr/local/etherlab && cmake --build build
cmake_minimum_required(VERSION 3.16)
project(ecat_cyclic C)

find_package(ethercat REQUIRED)
add_executable(ecat_cyclic main.c)
target_link_libraries(ecat_cyclic EtherLab::ethercat)
