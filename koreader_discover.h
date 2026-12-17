#pragma once

// Finds a KOReader reader on the local network. Broadcasts "KOREADER-BUTTON?"
// over UDP; the buttonlink.koplugin plugin replies "KOREADER-HERE <port> <name>".

#include <cstdio>
#include <cstring>
#include <string>

#include "lwip/inet.h"
#include "lwip/sockets.h"

#include "esphome/core/log.h"

namespace koreader_discover {

static const char *const TAG = "koreader_discover";
static const uint16_t DISCOVERY_PORT = 18080;
static const char QUERY[] = "KOREADER-BUTTON?";
static const char REPLY_PREFIX[] = "KOREADER-HERE ";

struct Reader {
  std::string host;
  int port = 0;
  std::string name;
};

// Parses a reply; returns false if it isn't one.
inline bool parse_reply(const char *msg, Reader &out) {
  const size_t prefix_len = sizeof(REPLY_PREFIX) - 1;
  if (strncmp(msg, REPLY_PREFIX, prefix_len) != 0)
    return false;
  int port = 0;
  int consumed = 0;
  if (sscanf(msg + prefix_len, "%d %n", &port, &consumed) < 1 || port < 1 || port > 65535)
    return false;
  out.port = port;
  out.name = consumed > 0 ? msg + prefix_len + consumed : "";
  return true;
}

// Blocks for at most attempts * wait_ms. Takes the first reader that answers.
inline bool find(Reader &out, int attempts = 3, int wait_ms = 300) {
  int sock = ::socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
  if (sock < 0) {
    ESP_LOGW(TAG, "Cannot open a UDP socket (errno %d)", errno);
    return false;
  }
  int yes = 1;
  ::setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &yes, sizeof(yes));
  struct timeval tv = {};
  tv.tv_usec = wait_ms * 1000;
  ::setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

  struct sockaddr_in dest = {};
  dest.sin_family = AF_INET;
  dest.sin_port = htons(DISCOVERY_PORT);
  dest.sin_addr.s_addr = htonl(INADDR_BROADCAST);

  bool found = false;
  for (int i = 0; i < attempts && !found; i++) {
    if (::sendto(sock, QUERY, sizeof(QUERY) - 1, 0, (struct sockaddr *) &dest, sizeof(dest)) < 0) {
      ESP_LOGW(TAG, "Broadcast failed (errno %d)", errno);
      break;
    }
    // Read replies until one parses or the wait runs out.
    while (true) {
      char buf[128];
      struct sockaddr_in from = {};
      socklen_t from_len = sizeof(from);
      int n = ::recvfrom(sock, buf, sizeof(buf) - 1, 0, (struct sockaddr *) &from, &from_len);
      if (n < 0)
        break;
      buf[n] = '\0';
      if (!parse_reply(buf, out))
        continue;
      char ip[INET_ADDRSTRLEN];
      inet_ntoa_r(from.sin_addr, ip, sizeof(ip));
      out.host = ip;
      found = true;
      break;
    }
  }
  ::close(sock);

  if (found) {
    ESP_LOGI(TAG, "Found %s at %s:%d", out.name.c_str(), out.host.c_str(), out.port);
  } else {
    ESP_LOGW(TAG, "No KOReader answered");
  }
  return found;
}

}  // namespace koreader_discover
