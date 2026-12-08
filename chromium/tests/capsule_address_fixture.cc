#include <cassert>
#include <string>
#include <string_view>
// URL parsing, security classification and Views are presentation boundaries.
struct GURL {
  std::string value;
  const std::string& spec()const{return value;}
  bool has_host()const{return true;}
  std::string host()const{return "fixture.test";}
  bool has_port()const{return false;}
  std::string port()const{return {};}
  bool SchemeIs(const char* scheme)const{return value.starts_with(std::string(scheme)+":");}
};
namespace base {std::u16string UTF8ToUTF16(const std::string& s){return {s.begin(),s.end()};}}
namespace net {bool IsCertStatusError(int s){return s!=0;}}
struct Entry {struct SSL{int cert_status=0;} ssl;const SSL& GetSSL()const{return ssl;}};
struct Controller {Entry entry;Entry* GetLastCommittedEntry(){return &entry;}};
struct Contents {GURL url{"https://fixture.test/"};Controller controller;
  const GURL& GetLastCommittedURL()const{return url;}Controller& GetController(){return controller;}};
struct Field {
  std::u16string text,tooltip,title;bool focus=false,warning=false;
  void SetDisplayTitle(std::u16string s){title=s;}
  void SetText(std::u16string s){text=s;}const std::u16string& GetText()const{return text;}
  void SetTooltipText(std::u16string s){tooltip=s;}void SetSecurityWarning(bool v){warning=v;}
  bool HasFocus()const{return focus;}
};
struct Keyboard {bool editing=false;bool IsAddressEditing()const{return editing;}};
struct Window {
  Contents content;Field field;Keyboard keyboard;
  Contents* contents_=&content;Field* address_=&field;Keyboard* keyboard_=&keyboard;
  bool internal=false;GURL internal_route_{"pb://settings/"};std::u16string internal_title_=u"Settings";
  bool InternalPageVisible()const{return internal;}
  std::u16string Text(const char*)const{return u"warning";}
  void UpdateCapsuleAddress();
};
PRODUCTION_METHODS
int main(){
  Window w;w.internal=true;w.UpdateCapsuleAddress();
  // Internal pages show their title; the editable text stays the route.
  assert(w.field.text==u"pb://settings/" && w.field.title==u"Settings");
  w.internal=false;w.field.focus=false;w.UpdateCapsuleAddress();
  assert(w.field.text==u"https://fixture.test/" && w.field.title.empty());
  w.field.focus=true;w.field.text=u"focused native draft";
  w.content.url.value="http://fixture.test/late";w.UpdateCapsuleAddress();
  assert(w.field.text==u"focused native draft" && w.field.title.empty() && w.field.warning);
  w.field.focus=false;w.UpdateCapsuleAddress();
  assert(w.field.text==u"http://fixture.test/late");
  w.keyboard.editing=true;w.field.text=u"unfinished address";
  w.content.url.value="http://fixture.test/next";w.UpdateCapsuleAddress();
  assert(w.field.text==u"unfinished address" && w.field.warning);
  w.keyboard.editing=false;w.UpdateCapsuleAddress();
  assert(w.field.text==u"http://fixture.test/next");
  w.internal=true;w.field.focus=true;w.field.text=u"new internal draft";w.UpdateCapsuleAddress();
  assert(w.field.text==u"new internal draft" && w.field.title==u"Settings");
  w.field.focus=false;w.UpdateCapsuleAddress();
  assert(w.field.text==u"pb://settings/" && !w.field.warning);
}
