#pragma once
#define BOOST_BIND_GLOBAL_PLACEHOLDERS
#include <boost/beast/core.hpp>
#include <boost/beast/http.hpp>
#include <boost/beast/version.hpp>
#include <boost/property_tree/ptree.hpp>
#include <cstdint>
#include <string>

namespace beast = boost::beast;
namespace http = beast::http;

namespace hmi_http
{
// 业务逻辑：根据 HTTP 请求生成 HTTP 响应（使用 Boost.Beast）
http::response<http::string_body> handle_request(http::request<http::string_body>&& req);

}  // namespace hmi_http
