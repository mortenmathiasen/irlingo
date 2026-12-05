#ifndef REMOTES_H
#define REMOTES_H

#include <stddef.h>

/// @file
/// Finding the remotes installed in remote directories.
///
/// Remote configuration files are JSON files in one or more remote
/// directories, optionally in subdirectories, e.g. sony/RM-ED009.json.
/// A remote is named by its path below the remote directory without the
/// .json suffix ("sony/RM-ED009"), or just by its file name ("RM-ED009")
/// when that is unique.
/// @ingroup linux

/// @addtogroup linux
/// @{

/// A list of remote names
typedef struct {
  char **names;  ///< Sorted remote names, e.g. "sony/RM-ED009"
  size_t count;  ///< The number of names
} remoteListT;

/// List the remotes in the given directories. A name found in more than one
/// directory is listed once. Free the list with freeRemoteList().
void listRemotes(const char *const dirs[], size_t dirCount, remoteListT *list);
/// Free the names of a list and empty it
void freeRemoteList(remoteListT *list);

/// Find the file for a remote name.
/// @param dirs      the remote directories, searched in this order
/// @param dirCount  the number of directories
/// @param name      a remote name, e.g. "sony/RM-ED009" or "RM-ED009"
/// @param path      the file path when found, to be freed
/// @param matches   the names matching an ambiguous name, when not NULL; free
///                  it with freeRemoteList()
/// @return the number of matching remotes: 1 when found, 0 when not found, and
///         more than 1 when a file name matches several remotes, e.g.
///         "dup" for "brand1/dup" and "brand2/dup"
size_t findRemote(const char *const dirs[], size_t dirCount, const char *name, char **path, remoteListT *matches);

/// @}

#endif
