// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// Only Mojo delivery, task runner and net containers are faked. The production
// ProfileProxyConfig class/methods and endpoint/preferences implementation run.
#include "pen_preferences.h"
#include "pen_proxy_endpoint.h"
#include <cassert>
#include <memory>
#include <optional>
#include <vector>
namespace base {
struct SequencedTaskRunner { static int GetCurrentDefault(){return 0;} };
template<class T> struct ObserverList {
  struct Unchecked {
    std::vector<T*> values;
    void AddObserver(T* t){values.push_back(t);}
    void RemoveObserver(T* t){std::erase(values,t);}
    struct Iterator {
      typename std::vector<T*>::iterator current;
      T& operator*(){return **current;}
      Iterator& operator++(){++current;return *this;}
      bool operator!=(const Iterator& b)const{return current!=b.current;}
    };
    Iterator begin(){return {values.begin()};}Iterator end(){return {values.end()};}
  };
};
}
namespace net {
constexpr int DefineNetworkTrafficAnnotation(const char*,const char*){return 0;}
struct ProxyServer {
  enum Scheme {SCHEME_HTTP};
  bool valid=false;bool is_valid()const{return valid;}
};
inline ProxyServer ProxyUriToProxyServer(const std::string& uri,ProxyServer::Scheme) {
  return {pen::ParseProxyEndpoint(uri).has_value()};
}
struct ProxyConfig {
  std::string rule="direct";
  ProxyConfig& proxy_rules(){return *this;}
  void ParseFromString(std::string s){rule=std::move(s);}
  static ProxyConfig CreateDirect(){return {};}
  bool Equals(const ProxyConfig& b)const{return rule==b.rule;}
};
struct ProxyConfigWithAnnotation {
  ProxyConfig config;
  ProxyConfigWithAnnotation()=default;
  ProxyConfigWithAnnotation(ProxyConfig c,int):config(std::move(c)){}
  static ProxyConfigWithAnnotation CreateDirect(){return {};}
  const ProxyConfig& value()const{return config;}
};
struct ProxyConfigService {
  enum ConfigAvailability {CONFIG_PENDING,CONFIG_VALID,CONFIG_UNSET};
  struct Observer {
    virtual ~Observer()=default;
    virtual void OnProxyConfigChanged(const ProxyConfigWithAnnotation&,ConfigAvailability)=0;
  };
  virtual ~ProxyConfigService()=default;
  virtual void AddObserver(Observer*)=0;
  virtual void RemoveObserver(Observer*)=0;
  virtual ConfigAvailability GetLatestProxyConfig(ProxyConfigWithAnnotation*)=0;
  virtual void OnLazyPoll(){}
  virtual bool UsesPolling(){return false;}
  static std::unique_ptr<ProxyConfigService> CreateSystemProxyConfigService(int);
};
struct SystemProxy final:ProxyConfigService {
  std::vector<Observer*> observers;
  ConfigAvailability availability=CONFIG_UNSET;
  std::string rule="system-proxy";unsigned polls=0;
  void AddObserver(Observer* o)override{observers.push_back(o);}
  void RemoveObserver(Observer* o)override{std::erase(observers,o);}
  ConfigAvailability GetLatestProxyConfig(ProxyConfigWithAnnotation* c)override {
    c->config.rule=rule;return availability;
  }
  void OnLazyPoll()override{++polls;}
  bool UsesPolling()override{return true;}
  void Publish(ConfigAvailability state) {
    availability=state;
    for(auto* o:observers)o->OnProxyConfigChanged(ProxyConfigWithAnnotation({rule},0),state);
  }
};
inline std::unique_ptr<ProxyConfigService> ProxyConfigService::CreateSystemProxyConfigService(int) {
  return std::make_unique<SystemProxy>();
}
}
namespace network::mojom {
struct ProxyConfigClient {
  std::vector<std::string> updates;
  void OnProxyConfigUpdated(const net::ProxyConfigWithAnnotation& c){updates.push_back(c.config.rule);}
};
struct NetworkContextParams {
  std::shared_ptr<ProxyConfigClient> proxy_config_client_receiver;
  std::optional<net::ProxyConfigWithAnnotation> initial_proxy_config;
};
}
namespace mojo {
template<class T> struct Remote {
  std::shared_ptr<T> value;
  std::shared_ptr<T> BindNewPipeAndPassReceiver(){value=std::make_shared<T>();return value;}
  T* operator->(){return value.get();}
};
template<class T> struct RemoteSet {
  std::vector<Remote<T>> values;
  void Add(Remote<T> v){values.push_back(std::move(v));}
  auto begin(){return values.begin();}auto end(){return values.end();}
};
}
