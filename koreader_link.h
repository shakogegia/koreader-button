#pragma once

// Talks to buttonlink.koplugin on the reader over UDP:
//
//   find: broadcast "KOREADER-BUTTON?"      -> "KOREADER-HERE <port> <name>"
//   turn: "KOREADER-TURN <seq> <pages>"     -> "KOREADER-OK <seq>"
//                                           or "KOREADER-NOBOOK <seq>"
//
// A turn is resent with the same seq until it is answered. The plugin turns
// the page once per seq, so a lost reply never turns two pages.

#include <cstdio>
#include <cstring>
#include <string>

#include "esp_idf_version.h"
#include "esp_random.h"
#include "esp_sleep.h"
#include "lwip/inet.h"
#include "lwip/sockets.h"

#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"

namespace koreader_link {

static const char *const TAG = "koreader_link";
static const uint16_t DISCOVERY_PORT = 18080;
static const char QUERY[] = "KOREADER-BUTTON?";
static const char REPLY_PREFIX[] = "KOREADER-HERE ";

struct Reader {
  std::string host;
  int port = 0;
  std::string name;
};

enum class Result { OK, NO_BOOK, NO_REPLY, ERROR };

struct Turn {
  Result result = Result::NO_REPLY;
  uint32_t ms = 0;
};

// A UDP socket whose reads give up after wait_ms; -1 on failure.
inline int open_socket(int wait_ms) {
  int sock = ::socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
  if (sock < 0) {
    ESP_LOGW(TAG, "Cannot open a UDP socket (errno %d)", errno);
    return -1;
  }
  struct timeval tv = {};
  tv.tv_sec = wait_ms / 1000;
  tv.tv_usec = (wait_ms % 1000) * 1000;
  ::setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
  return sock;
}

// Parses a find reply; returns false if it isn't one.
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
  int sock = open_socket(wait_ms);
  if (sock < 0)
    return false;
  int yes = 1;
  ::setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &yes, sizeof(yes));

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

// The most recent turn, for the config's conditions and status.
inline Turn &last() {
  static Turn t;
  return t;
}

// Turns `pages` pages (negative: back). Blocks for at most attempts * wait_ms.
// Also kept as last().
inline Turn turn(const std::string &host, int port, int pages, int attempts = 3, int wait_ms = 250) {
  static uint32_t seq = esp_random();
  seq++;
  Turn t;

  struct sockaddr_in dest = {};
  dest.sin_family = AF_INET;
  dest.sin_port = htons(port);
  if (port < 1 || port > 65535 || inet_aton(host.c_str(), &dest.sin_addr) == 0) {
    ESP_LOGW(TAG, "No reader address (host '%s', port %d)", host.c_str(), port);
    return last() = t;
  }
  int sock = open_socket(wait_ms);
  if (sock < 0) {
    t.result = Result::ERROR;
    return last() = t;
  }

  char msg[48];
  int len = snprintf(msg, sizeof(msg), "KOREADER-TURN %u %d", (unsigned) seq, pages);
  const uint32_t start = esphome::millis();
  for (int i = 0; i < attempts && t.result == Result::NO_REPLY; i++) {
    if (::sendto(sock, msg, len, 0, (struct sockaddr *) &dest, sizeof(dest)) < 0) {
      ESP_LOGW(TAG, "Send failed (errno %d)", errno);
      t.result = Result::ERROR;
      break;
    }
    // Read replies until ours arrives or the wait runs out.
    while (true) {
      char buf[64];
      int n = ::recvfrom(sock, buf, sizeof(buf) - 1, 0, nullptr, nullptr);
      if (n < 0)
        break;
      buf[n] = '\0';
      char word[16];
      unsigned got = 0;
      if (sscanf(buf, "KOREADER-%15s %u", word, &got) != 2 || got != seq)
        continue;
      if (strcmp(word, "OK") == 0) {
        t.result = Result::OK;
        break;
      }
      if (strcmp(word, "NOBOOK") == 0) {
        t.result = Result::NO_BOOK;
        break;
      }
    }
  }
  t.ms = esphome::millis() - start;
  ::close(sock);
  ESP_LOGD(TAG, "Turn %d: result %d after %u ms", pages, (int) t.result, (unsigned) t.ms);
  return last() = t;
}

// True when this boot is a wake from deep sleep by the button (GPIO wakeup).
inline bool woke_by_button() {
#if ESP_IDF_VERSION_MAJOR >= 6
  return (esp_sleep_get_wakeup_causes() & BIT(ESP_SLEEP_WAKEUP_GPIO)) != 0;
#else
  return esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_GPIO;
#endif
}

// For the "Last page turn" sensor.
inline std::string describe(int pages, const Turn &t) {
  const char *what = pages > 0 ? "Next" : "Previous";
  switch (t.result) {
    case Result::OK:
      return esphome::str_sprintf("%s: OK (%u ms)", what, (unsigned) t.ms);
    case Result::NO_BOOK:
      return esphome::str_sprintf("%s: no book open", what);
    case Result::NO_REPLY:
      return esphome::str_sprintf("%s: no reader answered (is the plugin on?)", what);
    default:
      return esphome::str_sprintf("%s: network error", what);
  }
}

}  // namespace koreader_link
