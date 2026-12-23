cmake_minimum_required(VERSION 3.20)
project(TEngine4 LANGUAGES C CXX ASM)

# First supported target: native Linux x86-64. Keep the established Windows
# build entrypoint until its resource embedding and regression suite are ported.
if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux" OR NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|amd64|AMD64)$" OR CMAKE_CROSSCOMPILING)
  message(FATAL_ERROR "This CMake baseline currently supports native Linux x86-64; use the existing Windows build for Windows.")
endif()
find_package(Python3 REQUIRED COMPONENTS Interpreter)
find_package(Threads REQUIRED)

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 11)
set(CMAKE_C_EXTENSIONS ON)
set(CMAKE_CXX_EXTENSIONS ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(SRC "${CMAKE_CURRENT_SOURCE_DIR}/src")
set(TE4_LUAJIT21_ROOT "" CACHE PATH "Prepared optional LuaJIT 2.1 source root")
if(TE4_LUAJIT21_ROOT)
  set(JIT "${TE4_LUAJIT21_ROOT}")
  if(NOT EXISTS "${JIT}/src/libluajit.a")
    message(FATAL_ERROR "Prepare the pinned LuaJIT candidate with tools/linux/prepare_luajit21.py first.")
  endif()
  add_library(te4-luajit21 STATIC IMPORTED)
  set_target_properties(te4-luajit21 PROPERTIES IMPORTED_LOCATION "${JIT}/src/libluajit.a")
  set(JIT_LINK te4-luajit21)
else()
  set(JIT "${SRC}/luajit2")
endif()
set(GEN "${CMAKE_CURRENT_BINARY_DIR}/luajit-generated")
file(MAKE_DIRECTORY "${GEN}")

# Explicit file-system dependencies; allow a normal distro installation or an
# isolated prefix via CMAKE_PREFIX_PATH.
find_path(SDL2_INCLUDE SDL.h PATH_SUFFIXES SDL2 REQUIRED)
find_path(SDL2_CONFIG_INCLUDE SDL2/_real_SDL_config.h PATH_SUFFIXES x86_64-linux-gnu)
find_path(GL_INCLUDE GL/gl.h REQUIRED)
find_path(X11_INCLUDE X11/Xlib.h REQUIRED)
find_path(AL_INCLUDE AL/al.h REQUIRED)
find_path(VORBIS_INCLUDE vorbis/vorbisfile.h REQUIRED)
find_path(PNG_INCLUDE png.h PATH_SUFFIXES libpng16 REQUIRED)
foreach(lib SDL2 SDL2_image SDL2_ttf GL GLU openal vorbisfile png16)
  find_library(TE4_LIB_${lib} NAMES ${lib} REQUIRED)
  list(APPEND TE4_DEPS "${TE4_LIB_${lib}}")
endforeach()

if(NOT TE4_LUAJIT21_ROOT)
add_executable(te4-minilua "${JIT}/src/host/minilua.c")
target_link_libraries(te4-minilua PRIVATE m)
file(GLOB BUILDMV_SOURCES CONFIGURE_DEPENDS "${JIT}/src/host/buildvm*.c")
add_custom_command(OUTPUT "${GEN}/buildvm_arch.h"
  COMMAND te4-minilua "${JIT}/dynasm/dynasm.lua" -D P64 -D JIT -D FFI -D FPU -D HFABI -D VER= -o "${GEN}/buildvm_arch.h" "${JIT}/src/vm_x86.dasc"
  DEPENDS te4-minilua "${JIT}/src/vm_x86.dasc" "${JIT}/dynasm/dynasm.lua" "${JIT}/dynasm/dasm_x86.lua"
  VERBATIM)
add_executable(te4-buildvm ${BUILDMV_SOURCES} "${GEN}/buildvm_arch.h")
target_include_directories(te4-buildvm PRIVATE "${GEN}" "${JIT}/src" "${JIT}/dynasm")
target_compile_options(te4-buildvm PRIVATE -fno-strict-aliasing)
set(JIT_LIB_INPUTS)
foreach(lib base math bit string table io os package debug jit ffi)
  list(APPEND JIT_LIB_INPUTS "${JIT}/src/lib_${lib}.c")
endforeach()
foreach(mode bcdef ffdef libdef recdef)
  add_custom_command(OUTPUT "${GEN}/lj_${mode}.h"
    COMMAND te4-buildvm -m ${mode} -o "${GEN}/lj_${mode}.h" ${JIT_LIB_INPUTS}
    DEPENDS te4-buildvm ${JIT_LIB_INPUTS} VERBATIM)
  list(APPEND JIT_GENERATED "${GEN}/lj_${mode}.h")
endforeach()
add_custom_command(OUTPUT "${GEN}/lj_folddef.h"
  COMMAND te4-buildvm -m folddef -o "${GEN}/lj_folddef.h" "${JIT}/src/lj_opt_fold.c"
  DEPENDS te4-buildvm "${JIT}/src/lj_opt_fold.c" VERBATIM)
add_custom_command(OUTPUT "${GEN}/lj_vm.s"
  COMMAND te4-buildvm -m elfasm -o "${GEN}/lj_vm.s"
  DEPENDS te4-buildvm VERBATIM)
list(APPEND JIT_GENERATED "${GEN}/lj_folddef.h" "${GEN}/lj_vm.s")
add_custom_target(te4-jit-generated DEPENDS ${JIT_GENERATED})
endif()

file(GLOB ENGINE CONFIGURE_DEPENDS "${SRC}/*.c")
set(THIRDPARTY)
foreach(dir physfs physfs/archivers zlib luasocket fov lpeg luaprofiler libtcod_import expat lxp luamd5 lzlib bzip2)
  file(GLOB files CONFIGURE_DEPENDS "${SRC}/${dir}/*.c")
  list(APPEND THIRDPARTY ${files})
endforeach()
list(REMOVE_ITEM THIRDPARTY "${SRC}/luasocket/wsocket.c")
list(APPEND THIRDPARTY "${SRC}/physfs/platform/unix.c" "${SRC}/physfs/platform/posix.c" "${SRC}/utf8proc/utf8proc.c")
file(GLOB WFC CONFIGURE_DEPENDS "${SRC}/wfc/*.cpp")
if(NOT TE4_LUAJIT21_ROOT)
  file(GLOB JIT_SOURCES CONFIGURE_DEPENDS "${JIT}/src/lj_*.c" "${JIT}/src/lib_*.c")
  list(APPEND THIRDPARTY ${JIT_SOURCES} "${GEN}/lj_vm.s")
endif()
add_library(te4-runtime STATIC ${THIRDPARTY} ${WFC})
if(NOT TE4_LUAJIT21_ROOT)
  add_dependencies(te4-runtime te4-jit-generated)
endif()

file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/build/options.lua" CORE_LINE REGEX "^TE4CORE_VERSION = [0-9]+")
string(REGEX REPLACE "^TE4CORE_VERSION = ([0-9]+).*" "\\1" TE4_CORE "${CORE_LINE}")
add_executable(t-engine ${ENGINE})
foreach(target te4-runtime t-engine)
  target_include_directories(${target} PRIVATE "${SRC}" "${SRC}/fov" "${SRC}/expat" "${SRC}/lxp" "${SRC}/libtcod_import" "${SRC}/physfs" "${SRC}/zlib" "${SRC}/bzip2" "${JIT}/src" "${JIT}/dynasm" "${GEN}" "${SDL2_INCLUDE}" "${GL_INCLUDE}" "${X11_INCLUDE}" "${AL_INCLUDE}" "${VORBIS_INCLUDE}" "${PNG_INCLUDE}")
  if(SDL2_CONFIG_INCLUDE)
    target_include_directories(${target} PRIVATE "${SDL2_CONFIG_INCLUDE}")
  endif()
  target_compile_definitions(${target} PRIVATE GLEW_STATIC SELFEXE_LINUX TE4CORE_VERSION=${TE4_CORE} TENGINE_HOME_PATH=".t-engine" PHYSFS_SUPPORTS_ZIP HAVE_MEMMOVE HAVE_UNISTD_H)
  target_compile_options(${target} PRIVATE "-iquote${SRC}/luasocket" -fno-strict-aliasing -fcommon "$<$<COMPILE_LANGUAGE:C>:-fgnu89-inline>" "$<$<COMPILE_LANGUAGE:C>:-Wno-error=incompatible-pointer-types>" "$<$<COMPILE_LANGUAGE:C>:-Wno-error=int-conversion>")
endforeach()
# These compatibility flags are confined to the original translation units;
# new code should not rely on them.
set_source_files_properties("${SRC}/wfc/lua_wfc.cpp" PROPERTIES COMPILE_OPTIONS -fpermissive)
# Legacy source calls this before its prototype. Keep the declaration local
# to the one translation unit until the native interface cleanup.
set_source_files_properties("${SRC}/particles.c" PROPERTIES COMPILE_OPTIONS "-include;${CMAKE_CURRENT_SOURCE_DIR}/cmake/particle-decl.h")
target_link_libraries(t-engine PRIVATE te4-runtime ${JIT_LINK} ${TE4_DEPS} Threads::Threads "${CMAKE_DL_LIBS}" m)
target_link_options(t-engine PRIVATE -Wl,-E)
target_compile_definitions(t-engine PRIVATE "$<$<CONFIG:Debug>:TE4_LUA_ALLOW_GENERIC_IO>")

# Preserve the upstream self-extracting bootstrap layout. The packaged binary
# goes under bin/Debug, so bootstrap identifies the unpacked game root.
if(TE4_LUAJIT21_ROOT)
  set(TE4_PACKAGED "${CMAKE_CURRENT_SOURCE_DIR}/bin/Debug/t-engine-luajit21")
else()
  set(TE4_PACKAGED "${CMAKE_CURRENT_SOURCE_DIR}/bin/Debug/t-engine")
endif()
add_custom_command(OUTPUT "${TE4_PACKAGED}"
  COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/cmake/pack_boot.py" "$<TARGET_FILE:t-engine>" "${CMAKE_CURRENT_SOURCE_DIR}/bootstrap/boot.lua" "${TE4_PACKAGED}"
  DEPENDS t-engine "${CMAKE_CURRENT_SOURCE_DIR}/bootstrap/boot.lua" "${CMAKE_CURRENT_SOURCE_DIR}/cmake/pack_boot.py"
  VERBATIM)
add_custom_target(te4-package ALL DEPENDS "${TE4_PACKAGED}")

# Optional isolated particle hot-path comparison (no actual renderer).
add_executable(te4-particle-bench EXCLUDE_FROM_ALL benchmarks/particles/bench.c "${SRC}/SFMT.c")
target_include_directories(te4-particle-bench PRIVATE "${SRC}" "${JIT}/src" "${SDL2_INCLUDE}" "${GL_INCLUDE}" "${X11_INCLUDE}")
if(SDL2_CONFIG_INCLUDE)
  target_include_directories(te4-particle-bench PRIVATE "${SDL2_CONFIG_INCLUDE}")
endif()
target_compile_options(te4-particle-bench PRIVATE -fgnu89-inline)
target_link_libraries(te4-particle-bench PRIVATE te4-runtime ${JIT_LINK} te4-runtime ${TE4_DEPS} Threads::Threads "${CMAKE_DL_LIBS}" m)

# Standalone regression of the gameplay/visual stream boundary.
add_executable(te4-rng-isolation EXCLUDE_FROM_ALL benchmarks/particles/rng_isolation.c "${SRC}/SFMT.c")
target_include_directories(te4-rng-isolation PRIVATE "${SRC}")
target_compile_options(te4-rng-isolation PRIVATE -fgnu89-inline)
target_link_libraries(te4-rng-isolation PRIVATE Threads::Threads m)
