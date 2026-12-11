#include <string.h>
// C reference of research/simd S4 (fused stage1 + structure tape), to bound what a better backend could reach.
#include <immintrin.h>
#include <stdint.h>
#include <stddef.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
static inline uint64_t eqm(__m512i w, char c){ return _mm512_cmpeq_epi8_mask(w,_mm512_set1_epi8(c)); }
static inline uint64_t setm(__m512i w, __m512i lo, __m512i hi){
  __m512i l=_mm512_and_si512(w,_mm512_set1_epi8(15)), h=_mm512_and_si512(_mm512_srli_epi16(w,4),_mm512_set1_epi8(15));
  return _mm512_test_epi8_mask(_mm512_shuffle_epi8(lo,l),_mm512_shuffle_epi8(hi,h)); }
static __m512i tbl(const char *m, int hi){ uint8_t t[16]={0}; for(int k=0;m[k];k++){ uint8_t x=m[k]; t[hi?x>>4:x&15]|=1<<k;} return _mm512_broadcast_i32x4(_mm_loadu_si128((void*)t)); }
static const uint64_t P5[1302]={0xeef453d6923bd65aULL,0x113faa2906a13b3fULL,0x9558b4661b6565f8ULL,0x4ac7ca59a424c507ULL,0xbaaee17fa23ebf76ULL,0x5d79bcf00d2df649ULL,0xe95a99df8ace6f53ULL,0xf4d82c2c107973dcULL,0x91d8a02bb6c10594ULL,0x79071b9b8a4be869ULL,0xb64ec836a47146f9ULL,0x9748e2826cdee284ULL,0xe3e27a444d8d98b7ULL,0xfd1b1b2308169b25ULL,0x8e6d8c6ab0787f72ULL,0xfe30f0f5e50e20f7ULL,0xb208ef855c969f4fULL,0xbdbd2d335e51a935ULL,0xde8b2b66b3bc4723ULL,0xad2c788035e61382ULL,0x8b16fb203055ac76ULL,0x4c3bcb5021afcc31ULL,0xaddcb9e83c6b1793ULL,0xdf4abe242a1bbf3dULL,0xd953e8624b85dd78ULL,0xd71d6dad34a2af0dULL,0x87d4713d6f33aa6bULL,0x8672648c40e5ad68ULL,0xa9c98d8ccb009506ULL,0x680efdaf511f18c2ULL,0xd43bf0effdc0ba48ULL,0x212bd1b2566def2ULL,0x84a57695fe98746dULL,0x14bb630f7604b57ULL,0xa5ced43b7e3e9188ULL,0x419ea3bd35385e2dULL,0xcf42894a5dce35eaULL,0x52064cac828675b9ULL,0x818995ce7aa0e1b2ULL,0x7343efebd1940993ULL,0xa1ebfb4219491a1fULL,0x1014ebe6c5f90bf8ULL,0xca66fa129f9b60a6ULL,0xd41a26e077774ef6ULL,0xfd00b897478238d0ULL,0x8920b098955522b4ULL,0x9e20735e8cb16382ULL,0x55b46e5f5d5535b0ULL,0xc5a890362fddbc62ULL,0xeb2189f734aa831dULL,0xf712b443bbd52b7bULL,0xa5e9ec7501d523e4ULL,0x9a6bb0aa55653b2dULL,0x47b233c92125366eULL,0xc1069cd4eabe89f8ULL,0x999ec0bb696e840aULL,0xf148440a256e2c76ULL,0xc00670ea43ca250dULL,0x96cd2a865764dbcaULL,0x380406926a5e5728ULL,0xbc807527ed3e12bcULL,0xc605083704f5ecf2ULL,0xeba09271e88d976bULL,0xf7864a44c633682eULL,0x93445b8731587ea3ULL,0x7ab3ee6afbe0211dULL,0xb8157268fdae9e4cULL,0x5960ea05bad82964ULL,0xe61acf033d1a45dfULL,0x6fb92487298e33bdULL,0x8fd0c16206306babULL,0xa5d3b6d479f8e056ULL,0xb3c4f1ba87bc8696ULL,0x8f48a4899877186cULL,0xe0b62e2929aba83cULL,0x331acdabfe94de87ULL,0x8c71dcd9ba0b4925ULL,0x9ff0c08b7f1d0b14ULL,0xaf8e5410288e1b6fULL,0x7ecf0ae5ee44dd9ULL,0xdb71e91432b1a24aULL,0xc9e82cd9f69d6150ULL,0x892731ac9faf056eULL,0xbe311c083a225cd2ULL,0xab70fe17c79ac6caULL,0x6dbd630a48aaf406ULL,0xd64d3d9db981787dULL,0x92cbbccdad5b108ULL,0x85f0468293f0eb4eULL,0x25bbf56008c58ea5ULL,0xa76c582338ed2621ULL,0xaf2af2b80af6f24eULL,0xd1476e2c07286faaULL,0x1af5af660db4aee1ULL,0x82cca4db847945caULL,0x50d98d9fc890ed4dULL,0xa37fce126597973cULL,0xe50ff107bab528a0ULL,0xcc5fc196fefd7d0cULL,0x1e53ed49a96272c8ULL,0xff77b1fcbebcdc4fULL,0x25e8e89c13bb0f7aULL,0x9faacf3df73609b1ULL,0x77b191618c54e9acULL,0xc795830d75038c1dULL,0xd59df5b9ef6a2417ULL,0xf97ae3d0d2446f25ULL,0x4b0573286b44ad1dULL,0x9becce62836ac577ULL,0x4ee367f9430aec32ULL,0xc2e801fb244576d5ULL,0x229c41f793cda73fULL,0xf3a20279ed56d48aULL,0x6b43527578c1110fULL,0x9845418c345644d6ULL,0x830a13896b78aaa9ULL,0xbe5691ef416bd60cULL,0x23cc986bc656d553ULL,0xedec366b11c6cb8fULL,0x2cbfbe86b7ec8aa8ULL,0x94b3a202eb1c3f39ULL,0x7bf7d71432f3d6a9ULL,0xb9e08a83a5e34f07ULL,0xdaf5ccd93fb0cc53ULL,0xe858ad248f5c22c9ULL,0xd1b3400f8f9cff68ULL,0x91376c36d99995beULL,0x23100809b9c21fa1ULL,0xb58547448ffffb2dULL,0xabd40a0c2832a78aULL,0xe2e69915b3fff9f9ULL,0x16c90c8f323f516cULL,0x8dd01fad907ffc3bULL,0xae3da7d97f6792e3ULL,0xb1442798f49ffb4aULL,0x99cd11cfdf41779cULL,0xdd95317f31c7fa1dULL,0x40405643d711d583ULL,0x8a7d3eef7f1cfc52ULL,0x482835ea666b2572ULL,0xad1c8eab5ee43b66ULL,0xda3243650005eecfULL,0xd863b256369d4a40ULL,0x90bed43e40076a82ULL,0x873e4f75e2224e68ULL,0x5a7744a6e804a291ULL,0xa90de3535aaae202ULL,0x711515d0a205cb36ULL,0xd3515c2831559a83ULL,0xd5a5b44ca873e03ULL,0x8412d9991ed58091ULL,0xe858790afe9486c2ULL,0xa5178fff668ae0b6ULL,0x626e974dbe39a872ULL,0xce5d73ff402d98e3ULL,0xfb0a3d212dc8128fULL,0x80fa687f881c7f8eULL,0x7ce66634bc9d0b99ULL,0xa139029f6a239f72ULL,0x1c1fffc1ebc44e80ULL,0xc987434744ac874eULL,0xa327ffb266b56220ULL,0xfbe9141915d7a922ULL,0x4bf1ff9f0062baa8ULL,0x9d71ac8fada6c9b5ULL,0x6f773fc3603db4a9ULL,0xc4ce17b399107c22ULL,0xcb550fb4384d21d3ULL,0xf6019da07f549b2bULL,0x7e2a53a146606a48ULL,0x99c102844f94e0fbULL,0x2eda7444cbfc426dULL,0xc0314325637a1939ULL,0xfa911155fefb5308ULL,0xf03d93eebc589f88ULL,0x793555ab7eba27caULL,0x96267c7535b763b5ULL,0x4bc1558b2f3458deULL,0xbbb01b9283253ca2ULL,0x9eb1aaedfb016f16ULL,0xea9c227723ee8bcbULL,0x465e15a979c1cadcULL,0x92a1958a7675175fULL,0xbfacd89ec191ec9ULL,0xb749faed14125d36ULL,0xcef980ec671f667bULL,0xe51c79a85916f484ULL,0x82b7e12780e7401aULL,0x8f31cc0937ae58d2ULL,0xd1b2ecb8b0908810ULL,0xb2fe3f0b8599ef07ULL,0x861fa7e6dcb4aa15ULL,0xdfbdcece67006ac9ULL,0x67a791e093e1d49aULL,0x8bd6a141006042bdULL,0xe0c8bb2c5c6d24e0ULL,0xaecc49914078536dULL,0x58fae9f773886e18ULL,0xda7f5bf590966848ULL,0xaf39a475506a899eULL,0x888f99797a5e012dULL,0x6d8406c952429603ULL,0xaab37fd7d8f58178ULL,0xc8e5087ba6d33b83ULL,0xd5605fcdcf32e1d6ULL,0xfb1e4a9a90880a64ULL,0x855c3be0a17fcd26ULL,0x5cf2eea09a55067fULL,0xa6b34ad8c9dfc06fULL,0xf42faa48c0ea481eULL,0xd0601d8efc57b08bULL,0xf13b94daf124da26ULL,0x823c12795db6ce57ULL,0x76c53d08d6b70858ULL,0xa2cb1717b52481edULL,0x54768c4b0c64ca6eULL,0xcb7ddcdda26da268ULL,0xa9942f5dcf7dfd09ULL,0xfe5d54150b090b02ULL,0xd3f93b35435d7c4cULL,0x9efa548d26e5a6e1ULL,0xc47bc5014a1a6dafULL,0xc6b8e9b0709f109aULL,0x359ab6419ca1091bULL,0xf867241c8cc6d4c0ULL,0xc30163d203c94b62ULL,0x9b407691d7fc44f8ULL,0x79e0de63425dcf1dULL,0xc21094364dfb5636ULL,0x985915fc12f542e4ULL,0xf294b943e17a2bc4ULL,0x3e6f5b7b17b2939dULL,0x979cf3ca6cec5b5aULL,0xa705992ceecf9c42ULL,0xbd8430bd08277231ULL,0x50c6ff782a838353ULL,0xece53cec4a314ebdULL,0xa4f8bf5635246428ULL,0x940f4613ae5ed136ULL,0x871b7795e136be99ULL,0xb913179899f68584ULL,0x28e2557b59846e3fULL,0xe757dd7ec07426e5ULL,0x331aeada2fe589cfULL,0x9096ea6f3848984fULL,0x3ff0d2c85def7621ULL,0xb4bca50b065abe63ULL,0xfed077a756b53a9ULL,0xe1ebce4dc7f16dfbULL,0xd3e8495912c62894ULL,0x8d3360f09cf6e4bdULL,0x64712dd7abbbd95cULL,0xb080392cc4349decULL,0xbd8d794d96aacfb3ULL,0xdca04777f541c567ULL,0xecf0d7a0fc5583a0ULL,0x89e42caaf9491b60ULL,0xf41686c49db57244ULL,0xac5d37d5b79b6239ULL,0x311c2875c522ced5ULL,0xd77485cb25823ac7ULL,0x7d633293366b828bULL,0x86a8d39ef77164bcULL,0xae5dff9c02033197ULL,0xa8530886b54dbdebULL,0xd9f57f830283fdfcULL,0xd267caa862a12d66ULL,0xd072df63c324fd7bULL,0x8380dea93da4bc60ULL,0x4247cb9e59f71e6dULL,0xa46116538d0deb78ULL,0x52d9be85f074e608ULL,0xcd795be870516656ULL,0x67902e276c921f8bULL,0x806bd9714632dff6ULL,0xba1cd8a3db53b6ULL,0xa086cfcd97bf97f3ULL,0x80e8a40eccd228a4ULL,0xc8a883c0fdaf7df0ULL,0x6122cd128006b2cdULL,0xfad2a4b13d1b5d6cULL,0x796b805720085f81ULL,0x9cc3a6eec6311a63ULL,0xcbe3303674053bb0ULL,0xc3f490aa77bd60fcULL,0xbedbfc4411068a9cULL,0xf4f1b4d515acb93bULL,0xee92fb5515482d44ULL,0x991711052d8bf3c5ULL,0x751bdd152d4d1c4aULL,0xbf5cd54678eef0b6ULL,0xd262d45a78a0635dULL,0xef340a98172aace4ULL,0x86fb897116c87c34ULL,0x9580869f0e7aac0eULL,0xd45d35e6ae3d4da0ULL,0xbae0a846d2195712ULL,0x8974836059cca109ULL,0xe998d258869facd7ULL,0x2bd1a438703fc94bULL,0x91ff83775423cc06ULL,0x7b6306a34627ddcfULL,0xb67f6455292cbf08ULL,0x1a3bc84c17b1d542ULL,0xe41f3d6a7377eecaULL,0x20caba5f1d9e4a93ULL,0x8e938662882af53eULL,0x547eb47b7282ee9cULL,0xb23867fb2a35b28dULL,0xe99e619a4f23aa43ULL,0xdec681f9f4c31f31ULL,0x6405fa00e2ec94d4ULL,0x8b3c113c38f9f37eULL,0xde83bc408dd3dd04ULL,0xae0b158b4738705eULL,0x9624ab50b148d445ULL,0xd98ddaee19068c76ULL,0x3badd624dd9b0957ULL,0x87f8a8d4cfa417c9ULL,0xe54ca5d70a80e5d6ULL,0xa9f6d30a038d1dbcULL,0x5e9fcf4ccd211f4cULL,0xd47487cc8470652bULL,0x7647c3200069671fULL,0x84c8d4dfd2c63f3bULL,0x29ecd9f40041e073ULL,0xa5fb0a17c777cf09ULL,0xf468107100525890ULL,0xcf79cc9db955c2ccULL,0x7182148d4066eeb4ULL,0x81ac1fe293d599bfULL,0xc6f14cd848405530ULL,0xa21727db38cb002fULL,0xb8ada00e5a506a7cULL,0xca9cf1d206fdc03bULL,0xa6d90811f0e4851cULL,0xfd442e4688bd304aULL,0x908f4a166d1da663ULL,0x9e4a9cec15763e2eULL,0x9a598e4e043287feULL,0xc5dd44271ad3cdbaULL,0x40eff1e1853f29fdULL,0xf7549530e188c128ULL,0xd12bee59e68ef47cULL,0x9a94dd3e8cf578b9ULL,0x82bb74f8301958ceULL,0xc13a148e3032d6e7ULL,0xe36a52363c1faf01ULL,0xf18899b1bc3f8ca1ULL,0xdc44e6c3cb279ac1ULL,0x96f5600f15a7b7e5ULL,0x29ab103a5ef8c0b9ULL,0xbcb2b812db11a5deULL,0x7415d448f6b6f0e7ULL,0xebdf661791d60f56ULL,0x111b495b3464ad21ULL,0x936b9fcebb25c995ULL,0xcab10dd900beec34ULL,0xb84687c269ef3bfbULL,0x3d5d514f40eea742ULL,0xe65829b3046b0afaULL,0xcb4a5a3112a5112ULL,0x8ff71a0fe2c2e6dcULL,0x47f0e785eaba72abULL,0xb3f4e093db73a093ULL,0x59ed216765690f56ULL,0xe0f218b8d25088b8ULL,0x306869c13ec3532cULL,0x8c974f7383725573ULL,0x1e414218c73a13fbULL,0xafbd2350644eeacfULL,0xe5d1929ef90898faULL,0xdbac6c247d62a583ULL,0xdf45f746b74abf39ULL,0x894bc396ce5da772ULL,0x6b8bba8c328eb783ULL,0xab9eb47c81f5114fULL,0x66ea92f3f326564ULL,0xd686619ba27255a2ULL,0xc80a537b0efefebdULL,0x8613fd0145877585ULL,0xbd06742ce95f5f36ULL,0xa798fc4196e952e7ULL,0x2c48113823b73704ULL,0xd17f3b51fca3a7a0ULL,0xf75a15862ca504c5ULL,0x82ef85133de648c4ULL,0x9a984d73dbe722fbULL,0xa3ab66580d5fdaf5ULL,0xc13e60d0d2e0ebbaULL,0xcc963fee10b7d1b3ULL,0x318df905079926a8ULL,0xffbbcfe994e5c61fULL,0xfdf17746497f7052ULL,0x9fd561f1fd0f9bd3ULL,0xfeb6ea8bedefa633ULL,0xc7caba6e7c5382c8ULL,0xfe64a52ee96b8fc0ULL,0xf9bd690a1b68637bULL,0x3dfdce7aa3c673b0ULL,0x9c1661a651213e2dULL,0x6bea10ca65c084eULL,0xc31bfa0fe5698db8ULL,0x486e494fcff30a62ULL,0xf3e2f893dec3f126ULL,0x5a89dba3c3efccfaULL,0x986ddb5c6b3a76b7ULL,0xf89629465a75e01cULL,0xbe89523386091465ULL,0xf6bbb397f1135823ULL,0xee2ba6c0678b597fULL,0x746aa07ded582e2cULL,0x94db483840b717efULL,0xa8c2a44eb4571cdcULL,0xba121a4650e4ddebULL,0x92f34d62616ce413ULL,0xe896a0d7e51e1566ULL,0x77b020baf9c81d17ULL,0x915e2486ef32cd60ULL,0xace1474dc1d122eULL,0xb5b5ada8aaff80b8ULL,0xd819992132456baULL,0xe3231912d5bf60e6ULL,0x10e1fff697ed6c69ULL,0x8df5efabc5979c8fULL,0xca8d3ffa1ef463c1ULL,0xb1736b96b6fd83b3ULL,0xbd308ff8a6b17cb2ULL,0xddd0467c64bce4a0ULL,0xac7cb3f6d05ddbdeULL,0x8aa22c0dbef60ee4ULL,0x6bcdf07a423aa96bULL,0xad4ab7112eb3929dULL,0x86c16c98d2c953c6ULL,0xd89d64d57a607744ULL,0xe871c7bf077ba8b7ULL,0x87625f056c7c4a8bULL,0x11471cd764ad4972ULL,0xa93af6c6c79b5d2dULL,0xd598e40d3dd89bcfULL,0xd389b47879823479ULL,0x4aff1d108d4ec2c3ULL,0x843610cb4bf160cbULL,0xcedf722a585139baULL,0xa54394fe1eedb8feULL,0xc2974eb4ee658828ULL,0xce947a3da6a9273eULL,0x733d226229feea32ULL,0x811ccc668829b887ULL,0x806357d5a3f525fULL,0xa163ff802a3426a8ULL,0xca07c2dcb0cf26f7ULL,0xc9bcff6034c13052ULL,0xfc89b393dd02f0b5ULL,0xfc2c3f3841f17c67ULL,0xbbac2078d443ace2ULL,0x9d9ba7832936edc0ULL,0xd54b944b84aa4c0dULL,0xc5029163f384a931ULL,0xa9e795e65d4df11ULL,0xf64335bcf065d37dULL,0x4d4617b5ff4a16d5ULL,0x99ea0196163fa42eULL,0x504bced1bf8e4e45ULL,0xc06481fb9bcf8d39ULL,0xe45ec2862f71e1d6ULL,0xf07da27a82c37088ULL,0x5d767327bb4e5a4cULL,0x964e858c91ba2655ULL,0x3a6a07f8d510f86fULL,0xbbe226efb628afeaULL,0x890489f70a55368bULL,0xeadab0aba3b2dbe5ULL,0x2b45ac74ccea842eULL,0x92c8ae6b464fc96fULL,0x3b0b8bc90012929dULL,0xb77ada0617e3bbcbULL,0x9ce6ebb40173744ULL,0xe55990879ddcaabdULL,0xcc420a6a101d0515ULL,0x8f57fa54c2a9eab6ULL,0x9fa946824a12232dULL,0xb32df8e9f3546564ULL,0x47939822dc96abf9ULL,0xdff9772470297ebdULL,0x59787e2b93bc56f7ULL,0x8bfbea76c619ef36ULL,0x57eb4edb3c55b65aULL,0xaefae51477a06b03ULL,0xede622920b6b23f1ULL,0xdab99e59958885c4ULL,0xe95fab368e45ecedULL,0x88b402f7fd75539bULL,0x11dbcb0218ebb414ULL,0xaae103b5fcd2a881ULL,0xd652bdc29f26a119ULL,0xd59944a37c0752a2ULL,0x4be76d3346f0495fULL,0x857fcae62d8493a5ULL,0x6f70a4400c562ddbULL,0xa6dfbd9fb8e5b88eULL,0xcb4ccd500f6bb952ULL,0xd097ad07a71f26b2ULL,0x7e2000a41346a7a7ULL,0x825ecc24c873782fULL,0x8ed400668c0c28c8ULL,0xa2f67f2dfa90563bULL,0x728900802f0f32faULL,0xcbb41ef979346bcaULL,0x4f2b40a03ad2ffb9ULL,0xfea126b7d78186bcULL,0xe2f610c84987bfa8ULL,0x9f24b832e6b0f436ULL,0xdd9ca7d2df4d7c9ULL,0xc6ede63fa05d3143ULL,0x91503d1c79720dbbULL,0xf8a95fcf88747d94ULL,0x75a44c6397ce912aULL,0x9b69dbe1b548ce7cULL,0xc986afbe3ee11abaULL,0xc24452da229b021bULL,0xfbe85badce996168ULL,0xf2d56790ab41c2a2ULL,0xfae27299423fb9c3ULL,0x97c560ba6b0919a5ULL,0xdccd879fc967d41aULL,0xbdb6b8e905cb600fULL,0x5400e987bbc1c920ULL,0xed246723473e3813ULL,0x290123e9aab23b68ULL,0x9436c0760c86e30bULL,0xf9a0b6720aaf6521ULL,0xb94470938fa89bceULL,0xf808e40e8d5b3e69ULL,0xe7958cb87392c2c2ULL,0xb60b1d1230b20e04ULL,0x90bd77f3483bb9b9ULL,0xb1c6f22b5e6f48c2ULL,0xb4ecd5f01a4aa828ULL,0x1e38aeb6360b1af3ULL,0xe2280b6c20dd5232ULL,0x25c6da63c38de1b0ULL,0x8d590723948a535fULL,0x579c487e5a38ad0eULL,0xb0af48ec79ace837ULL,0x2d835a9df0c6d851ULL,0xdcdb1b2798182244ULL,0xf8e431456cf88e65ULL,0x8a08f0f8bf0f156bULL,0x1b8e9ecb641b58ffULL,0xac8b2d36eed2dac5ULL,0xe272467e3d222f3fULL,0xd7adf884aa879177ULL,0x5b0ed81dcc6abb0fULL,0x86ccbb52ea94baeaULL,0x98e947129fc2b4e9ULL,0xa87fea27a539e9a5ULL,0x3f2398d747b36224ULL,0xd29fe4b18e88640eULL,0x8eec7f0d19a03aadULL,0x83a3eeeef9153e89ULL,0x1953cf68300424acULL,0xa48ceaaab75a8e2bULL,0x5fa8c3423c052dd7ULL,0xcdb02555653131b6ULL,0x3792f412cb06794dULL,0x808e17555f3ebf11ULL,0xe2bbd88bbee40bd0ULL,0xa0b19d2ab70e6ed6ULL,0x5b6aceaeae9d0ec4ULL,0xc8de047564d20a8bULL,0xf245825a5a445275ULL,0xfb158592be068d2eULL,0xeed6e2f0f0d56712ULL,0x9ced737bb6c4183dULL,0x55464dd69685606bULL,0xc428d05aa4751e4cULL,0xaa97e14c3c26b886ULL,0xf53304714d9265dfULL,0xd53dd99f4b3066a8ULL,0x993fe2c6d07b7fabULL,0xe546a8038efe4029ULL,0xbf8fdb78849a5f96ULL,0xde98520472bdd033ULL,0xef73d256a5c0f77cULL,0x963e66858f6d4440ULL,0x95a8637627989aadULL,0xdde7001379a44aa8ULL,0xbb127c53b17ec159ULL,0x5560c018580d5d52ULL,0xe9d71b689dde71afULL,0xaab8f01e6e10b4a6ULL,0x9226712162ab070dULL,0xcab3961304ca70e8ULL,0xb6b00d69bb55c8d1ULL,0x3d607b97c5fd0d22ULL,0xe45c10c42a2b3b05ULL,0x8cb89a7db77c506aULL,0x8eb98a7a9a5b04e3ULL,0x77f3608e92adb242ULL,0xb267ed1940f1c61cULL,0x55f038b237591ed3ULL,0xdf01e85f912e37a3ULL,0x6b6c46dec52f6688ULL,0x8b61313bbabce2c6ULL,0x2323ac4b3b3da015ULL,0xae397d8aa96c1b77ULL,0xabec975e0a0d081aULL,0xd9c7dced53c72255ULL,0x96e7bd358c904a21ULL,0x881cea14545c7575ULL,0x7e50d64177da2e54ULL,0xaa242499697392d2ULL,0xdde50bd1d5d0b9e9ULL,0xd4ad2dbfc3d07787ULL,0x955e4ec64b44e864ULL,0x84ec3c97da624ab4ULL,0xbd5af13bef0b113eULL,0xa6274bbdd0fadd61ULL,0xecb1ad8aeacdd58eULL,0xcfb11ead453994baULL,0x67de18eda5814af2ULL,0x81ceb32c4b43fcf4ULL,0x80eacf948770ced7ULL,0xa2425ff75e14fc31ULL,0xa1258379a94d028dULL,0xcad2f7f5359a3b3eULL,0x96ee45813a04330ULL,0xfd87b5f28300ca0dULL,0x8bca9d6e188853fcULL,0x9e74d1b791e07e48ULL,0x775ea264cf55347eULL,0xc612062576589ddaULL,0x95364afe032a819eULL,0xf79687aed3eec551ULL,0x3a83ddbd83f52205ULL,0x9abe14cd44753b52ULL,0xc4926a9672793543ULL,0xc16d9a0095928a27ULL,0x75b7053c0f178294ULL,0xf1c90080baf72cb1ULL,0x5324c68b12dd6339ULL,0x971da05074da7beeULL,0xd3f6fc16ebca5e04ULL,0xbce5086492111aeaULL,0x88f4bb1ca6bcf585ULL,0xec1e4a7db69561a5ULL,0x2b31e9e3d06c32e6ULL,0x9392ee8e921d5d07ULL,0x3aff322e62439fd0ULL,0xb877aa3236a4b449ULL,0x9befeb9fad487c3ULL,0xe69594bec44de15bULL,0x4c2ebe687989a9b4ULL,0x901d7cf73ab0acd9ULL,0xf9d37014bf60a11ULL,0xb424dc35095cd80fULL,0x538484c19ef38c95ULL,0xe12e13424bb40e13ULL,0x2865a5f206b06fbaULL,0x8cbccc096f5088cbULL,0xf93f87b7442e45d4ULL,0xafebff0bcb24aafeULL,0xf78f69a51539d749ULL,0xdbe6fecebdedd5beULL,0xb573440e5a884d1cULL,0x89705f4136b4a597ULL,0x31680a88f8953031ULL,0xabcc77118461cefcULL,0xfdc20d2b36ba7c3eULL,0xd6bf94d5e57a42bcULL,0x3d32907604691b4dULL,0x8637bd05af6c69b5ULL,0xa63f9a49c2c1b110ULL,0xa7c5ac471b478423ULL,0xfcf80dc33721d54ULL,0xd1b71758e219652bULL,0xd3c36113404ea4a9ULL,0x83126e978d4fdf3bULL,0x645a1cac083126eaULL,0xa3d70a3d70a3d70aULL,0x3d70a3d70a3d70a4ULL,0xccccccccccccccccULL,0xcccccccccccccccdULL,0x8000000000000000ULL,0x0ULL,0xa000000000000000ULL,0x0ULL,0xc800000000000000ULL,0x0ULL,0xfa00000000000000ULL,0x0ULL,0x9c40000000000000ULL,0x0ULL,0xc350000000000000ULL,0x0ULL,0xf424000000000000ULL,0x0ULL,0x9896800000000000ULL,0x0ULL,0xbebc200000000000ULL,0x0ULL,0xee6b280000000000ULL,0x0ULL,0x9502f90000000000ULL,0x0ULL,0xba43b74000000000ULL,0x0ULL,0xe8d4a51000000000ULL,0x0ULL,0x9184e72a00000000ULL,0x0ULL,0xb5e620f480000000ULL,0x0ULL,0xe35fa931a0000000ULL,0x0ULL,0x8e1bc9bf04000000ULL,0x0ULL,0xb1a2bc2ec5000000ULL,0x0ULL,0xde0b6b3a76400000ULL,0x0ULL,0x8ac7230489e80000ULL,0x0ULL,0xad78ebc5ac620000ULL,0x0ULL,0xd8d726b7177a8000ULL,0x0ULL,0x878678326eac9000ULL,0x0ULL,0xa968163f0a57b400ULL,0x0ULL,0xd3c21bcecceda100ULL,0x0ULL,0x84595161401484a0ULL,0x0ULL,0xa56fa5b99019a5c8ULL,0x0ULL,0xcecb8f27f4200f3aULL,0x0ULL,0x813f3978f8940984ULL,0x4000000000000000ULL,0xa18f07d736b90be5ULL,0x5000000000000000ULL,0xc9f2c9cd04674edeULL,0xa400000000000000ULL,0xfc6f7c4045812296ULL,0x4d00000000000000ULL,0x9dc5ada82b70b59dULL,0xf020000000000000ULL,0xc5371912364ce305ULL,0x6c28000000000000ULL,0xf684df56c3e01bc6ULL,0xc732000000000000ULL,0x9a130b963a6c115cULL,0x3c7f400000000000ULL,0xc097ce7bc90715b3ULL,0x4b9f100000000000ULL,0xf0bdc21abb48db20ULL,0x1e86d40000000000ULL,0x96769950b50d88f4ULL,0x1314448000000000ULL,0xbc143fa4e250eb31ULL,0x17d955a000000000ULL,0xeb194f8e1ae525fdULL,0x5dcfab0800000000ULL,0x92efd1b8d0cf37beULL,0x5aa1cae500000000ULL,0xb7abc627050305adULL,0xf14a3d9e40000000ULL,0xe596b7b0c643c719ULL,0x6d9ccd05d0000000ULL,0x8f7e32ce7bea5c6fULL,0xe4820023a2000000ULL,0xb35dbf821ae4f38bULL,0xdda2802c8a800000ULL,0xe0352f62a19e306eULL,0xd50b2037ad200000ULL,0x8c213d9da502de45ULL,0x4526f422cc340000ULL,0xaf298d050e4395d6ULL,0x9670b12b7f410000ULL,0xdaf3f04651d47b4cULL,0x3c0cdd765f114000ULL,0x88d8762bf324cd0fULL,0xa5880a69fb6ac800ULL,0xab0e93b6efee0053ULL,0x8eea0d047a457a00ULL,0xd5d238a4abe98068ULL,0x72a4904598d6d880ULL,0x85a36366eb71f041ULL,0x47a6da2b7f864750ULL,0xa70c3c40a64e6c51ULL,0x999090b65f67d924ULL,0xd0cf4b50cfe20765ULL,0xfff4b4e3f741cf6dULL,0x82818f1281ed449fULL,0xbff8f10e7a8921a4ULL,0xa321f2d7226895c7ULL,0xaff72d52192b6a0dULL,0xcbea6f8ceb02bb39ULL,0x9bf4f8a69f764490ULL,0xfee50b7025c36a08ULL,0x2f236d04753d5b4ULL,0x9f4f2726179a2245ULL,0x1d762422c946590ULL,0xc722f0ef9d80aad6ULL,0x424d3ad2b7b97ef5ULL,0xf8ebad2b84e0d58bULL,0xd2e0898765a7deb2ULL,0x9b934c3b330c8577ULL,0x63cc55f49f88eb2fULL,0xc2781f49ffcfa6d5ULL,0x3cbf6b71c76b25fbULL,0xf316271c7fc3908aULL,0x8bef464e3945ef7aULL,0x97edd871cfda3a56ULL,0x97758bf0e3cbb5acULL,0xbde94e8e43d0c8ecULL,0x3d52eeed1cbea317ULL,0xed63a231d4c4fb27ULL,0x4ca7aaa863ee4bddULL,0x945e455f24fb1cf8ULL,0x8fe8caa93e74ef6aULL,0xb975d6b6ee39e436ULL,0xb3e2fd538e122b44ULL,0xe7d34c64a9c85d44ULL,0x60dbbca87196b616ULL,0x90e40fbeea1d3a4aULL,0xbc8955e946fe31cdULL,0xb51d13aea4a488ddULL,0x6babab6398bdbe41ULL,0xe264589a4dcdab14ULL,0xc696963c7eed2dd1ULL,0x8d7eb76070a08aecULL,0xfc1e1de5cf543ca2ULL,0xb0de65388cc8ada8ULL,0x3b25a55f43294bcbULL,0xdd15fe86affad912ULL,0x49ef0eb713f39ebeULL,0x8a2dbf142dfcc7abULL,0x6e3569326c784337ULL,0xacb92ed9397bf996ULL,0x49c2c37f07965404ULL,0xd7e77a8f87daf7fbULL,0xdc33745ec97be906ULL,0x86f0ac99b4e8dafdULL,0x69a028bb3ded71a3ULL,0xa8acd7c0222311bcULL,0xc40832ea0d68ce0cULL,0xd2d80db02aabd62bULL,0xf50a3fa490c30190ULL,0x83c7088e1aab65dbULL,0x792667c6da79e0faULL,0xa4b8cab1a1563f52ULL,0x577001b891185938ULL,0xcde6fd5e09abcf26ULL,0xed4c0226b55e6f86ULL,0x80b05e5ac60b6178ULL,0x544f8158315b05b4ULL,0xa0dc75f1778e39d6ULL,0x696361ae3db1c721ULL,0xc913936dd571c84cULL,0x3bc3a19cd1e38e9ULL,0xfb5878494ace3a5fULL,0x4ab48a04065c723ULL,0x9d174b2dcec0e47bULL,0x62eb0d64283f9c76ULL,0xc45d1df942711d9aULL,0x3ba5d0bd324f8394ULL,0xf5746577930d6500ULL,0xca8f44ec7ee36479ULL,0x9968bf6abbe85f20ULL,0x7e998b13cf4e1ecbULL,0xbfc2ef456ae276e8ULL,0x9e3fedd8c321a67eULL,0xefb3ab16c59b14a2ULL,0xc5cfe94ef3ea101eULL,0x95d04aee3b80ece5ULL,0xbba1f1d158724a12ULL,0xbb445da9ca61281fULL,0x2a8a6e45ae8edc97ULL,0xea1575143cf97226ULL,0xf52d09d71a3293bdULL,0x924d692ca61be758ULL,0x593c2626705f9c56ULL,0xb6e0c377cfa2e12eULL,0x6f8b2fb00c77836cULL,0xe498f455c38b997aULL,0xb6dfb9c0f956447ULL,0x8edf98b59a373fecULL,0x4724bd4189bd5eacULL,0xb2977ee300c50fe7ULL,0x58edec91ec2cb657ULL,0xdf3d5e9bc0f653e1ULL,0x2f2967b66737e3edULL,0x8b865b215899f46cULL,0xbd79e0d20082ee74ULL,0xae67f1e9aec07187ULL,0xecd8590680a3aa11ULL,0xda01ee641a708de9ULL,0xe80e6f4820cc9495ULL,0x884134fe908658b2ULL,0x3109058d147fdcddULL,0xaa51823e34a7eedeULL,0xbd4b46f0599fd415ULL,0xd4e5e2cdc1d1ea96ULL,0x6c9e18ac7007c91aULL,0x850fadc09923329eULL,0x3e2cf6bc604ddb0ULL,0xa6539930bf6bff45ULL,0x84db8346b786151cULL,0xcfe87f7cef46ff16ULL,0xe612641865679a63ULL,0x81f14fae158c5f6eULL,0x4fcb7e8f3f60c07eULL,0xa26da3999aef7749ULL,0xe3be5e330f38f09dULL,0xcb090c8001ab551cULL,0x5cadf5bfd3072cc5ULL,0xfdcb4fa002162a63ULL,0x73d9732fc7c8f7f6ULL,0x9e9f11c4014dda7eULL,0x2867e7fddcdd9afaULL,0xc646d63501a1511dULL,0xb281e1fd541501b8ULL,0xf7d88bc24209a565ULL,0x1f225a7ca91a4226ULL,0x9ae757596946075fULL,0x3375788de9b06958ULL,0xc1a12d2fc3978937ULL,0x52d6b1641c83aeULL,0xf209787bb47d6b84ULL,0xc0678c5dbd23a49aULL,0x9745eb4d50ce6332ULL,0xf840b7ba963646e0ULL,0xbd176620a501fbffULL,0xb650e5a93bc3d898ULL,0xec5d3fa8ce427affULL,0xa3e51f138ab4cebeULL,0x93ba47c980e98cdfULL,0xc66f336c36b10137ULL,0xb8a8d9bbe123f017ULL,0xb80b0047445d4184ULL,0xe6d3102ad96cec1dULL,0xa60dc059157491e5ULL,0x9043ea1ac7e41392ULL,0x87c89837ad68db2fULL,0xb454e4a179dd1877ULL,0x29babe4598c311fbULL,0xe16a1dc9d8545e94ULL,0xf4296dd6fef3d67aULL,0x8ce2529e2734bb1dULL,0x1899e4a65f58660cULL,0xb01ae745b101e9e4ULL,0x5ec05dcff72e7f8fULL,0xdc21a1171d42645dULL,0x76707543f4fa1f73ULL,0x899504ae72497ebaULL,0x6a06494a791c53a8ULL,0xabfa45da0edbde69ULL,0x487db9d17636892ULL,0xd6f8d7509292d603ULL,0x45a9d2845d3c42b6ULL,0x865b86925b9bc5c2ULL,0xb8a2392ba45a9b2ULL,0xa7f26836f282b732ULL,0x8e6cac7768d7141eULL,0xd1ef0244af2364ffULL,0x3207d795430cd926ULL,0x8335616aed761f1fULL,0x7f44e6bd49e807b8ULL,0xa402b9c5a8d3a6e7ULL,0x5f16206c9c6209a6ULL,0xcd036837130890a1ULL,0x36dba887c37a8c0fULL,0x802221226be55a64ULL,0xc2494954da2c9789ULL,0xa02aa96b06deb0fdULL,0xf2db9baa10b7bd6cULL,0xc83553c5c8965d3dULL,0x6f92829494e5acc7ULL,0xfa42a8b73abbf48cULL,0xcb772339ba1f17f9ULL,0x9c69a97284b578d7ULL,0xff2a760414536efbULL,0xc38413cf25e2d70dULL,0xfef5138519684abaULL,0xf46518c2ef5b8cd1ULL,0x7eb258665fc25d69ULL,0x98bf2f79d5993802ULL,0xef2f773ffbd97a61ULL,0xbeeefb584aff8603ULL,0xaafb550ffacfd8faULL,0xeeaaba2e5dbf6784ULL,0x95ba2a53f983cf38ULL,0x952ab45cfa97a0b2ULL,0xdd945a747bf26183ULL,0xba756174393d88dfULL,0x94f971119aeef9e4ULL,0xe912b9d1478ceb17ULL,0x7a37cd5601aab85dULL,0x91abb422ccb812eeULL,0xac62e055c10ab33aULL,0xb616a12b7fe617aaULL,0x577b986b314d6009ULL,0xe39c49765fdf9d94ULL,0xed5a7e85fda0b80bULL,0x8e41ade9fbebc27dULL,0x14588f13be847307ULL,0xb1d219647ae6b31cULL,0x596eb2d8ae258fc8ULL,0xde469fbd99a05fe3ULL,0x6fca5f8ed9aef3bbULL,0x8aec23d680043beeULL,0x25de7bb9480d5854ULL,0xada72ccc20054ae9ULL,0xaf561aa79a10ae6aULL,0xd910f7ff28069da4ULL,0x1b2ba1518094da04ULL,0x87aa9aff79042286ULL,0x90fb44d2f05d0842ULL,0xa99541bf57452b28ULL,0x353a1607ac744a53ULL,0xd3fa922f2d1675f2ULL,0x42889b8997915ce8ULL,0x847c9b5d7c2e09b7ULL,0x69956135febada11ULL,0xa59bc234db398c25ULL,0x43fab9837e699095ULL,0xcf02b2c21207ef2eULL,0x94f967e45e03f4bbULL,0x8161afb94b44f57dULL,0x1d1be0eebac278f5ULL,0xa1ba1ba79e1632dcULL,0x6462d92a69731732ULL,0xca28a291859bbf93ULL,0x7d7b8f7503cfdcfeULL,0xfcb2cb35e702af78ULL,0x5cda735244c3d43eULL,0x9defbf01b061adabULL,0x3a0888136afa64a7ULL,0xc56baec21c7a1916ULL,0x88aaa1845b8fdd0ULL,0xf6c69a72a3989f5bULL,0x8aad549e57273d45ULL,0x9a3c2087a63f6399ULL,0x36ac54e2f678864bULL,0xc0cb28a98fcf3c7fULL,0x84576a1bb416a7ddULL,0xf0fdf2d3f3c30b9fULL,0x656d44a2a11c51d5ULL,0x969eb7c47859e743ULL,0x9f644ae5a4b1b325ULL,0xbc4665b596706114ULL,0x873d5d9f0dde1feeULL,0xeb57ff22fc0c7959ULL,0xa90cb506d155a7eaULL,0x9316ff75dd87cbd8ULL,0x9a7f12442d588f2ULL,0xb7dcbf5354e9beceULL,0xc11ed6d538aeb2fULL,0xe5d3ef282a242e81ULL,0x8f1668c8a86da5faULL,0x8fa475791a569d10ULL,0xf96e017d694487bcULL,0xb38d92d760ec4455ULL,0x37c981dcc395a9acULL,0xe070f78d3927556aULL,0x85bbe253f47b1417ULL,0x8c469ab843b89562ULL,0x93956d7478ccec8eULL,0xaf58416654a6babbULL,0x387ac8d1970027b2ULL,0xdb2e51bfe9d0696aULL,0x6997b05fcc0319eULL,0x88fcf317f22241e2ULL,0x441fece3bdf81f03ULL,0xab3c2fddeeaad25aULL,0xd527e81cad7626c3ULL,0xd60b3bd56a5586f1ULL,0x8a71e223d8d3b074ULL,0x85c7056562757456ULL,0xf6872d5667844e49ULL,0xa738c6bebb12d16cULL,0xb428f8ac016561dbULL,0xd106f86e69d785c7ULL,0xe13336d701beba52ULL,0x82a45b450226b39cULL,0xecc0024661173473ULL,0xa34d721642b06084ULL,0x27f002d7f95d0190ULL,0xcc20ce9bd35c78a5ULL,0x31ec038df7b441f4ULL,0xff290242c83396ceULL,0x7e67047175a15271ULL,0x9f79a169bd203e41ULL,0xf0062c6e984d386ULL,0xc75809c42c684dd1ULL,0x52c07b78a3e60868ULL,0xf92e0c3537826145ULL,0xa7709a56ccdf8a82ULL,0x9bbcc7a142b17ccbULL,0x88a66076400bb691ULL,0xc2abf989935ddbfeULL,0x6acff893d00ea435ULL,0xf356f7ebf83552feULL,0x583f6b8c4124d43ULL,0x98165af37b2153deULL,0xc3727a337a8b704aULL,0xbe1bf1b059e9a8d6ULL,0x744f18c0592e4c5cULL,0xeda2ee1c7064130cULL,0x1162def06f79df73ULL,0x9485d4d1c63e8be7ULL,0x8addcb5645ac2ba8ULL,0xb9a74a0637ce2ee1ULL,0x6d953e2bd7173692ULL,0xe8111c87c5c1ba99ULL,0xc8fa8db6ccdd0437ULL,0x910ab1d4db9914a0ULL,0x1d9c9892400a22a2ULL,0xb54d5e4a127f59c8ULL,0x2503beb6d00cab4bULL,0xe2a0b5dc971f303aULL,0x2e44ae64840fd61dULL,0x8da471a9de737e24ULL,0x5ceaecfed289e5d2ULL,0xb10d8e1456105dadULL,0x7425a83e872c5f47ULL,0xdd50f1996b947518ULL,0xd12f124e28f77719ULL,0x8a5296ffe33cc92fULL,0x82bd6b70d99aaa6fULL,0xace73cbfdc0bfb7bULL,0x636cc64d1001550bULL,0xd8210befd30efa5aULL,0x3c47f7e05401aa4eULL,0x8714a775e3e95c78ULL,0x65acfaec34810a71ULL,0xa8d9d1535ce3b396ULL,0x7f1839a741a14d0dULL,0xd31045a8341ca07cULL,0x1ede48111209a050ULL,0x83ea2b892091e44dULL,0x934aed0aab460432ULL,0xa4e4b66b68b65d60ULL,0xf81da84d5617853fULL,0xce1de40642e3f4b9ULL,0x36251260ab9d668eULL,0x80d2ae83e9ce78f3ULL,0xc1d72b7c6b426019ULL,0xa1075a24e4421730ULL,0xb24cf65b8612f81fULL,0xc94930ae1d529cfcULL,0xdee033f26797b627ULL,0xfb9b7cd9a4a7443cULL,0x169840ef017da3b1ULL,0x9d412e0806e88aa5ULL,0x8e1f289560ee864eULL,0xc491798a08a2ad4eULL,0xf1a6f2bab92a27e2ULL,0xf5b5d7ec8acb58a2ULL,0xae10af696774b1dbULL,0x9991a6f3d6bf1765ULL,0xacca6da1e0a8ef29ULL,0xbff610b0cc6edd3fULL,0x17fd090a58d32af3ULL,0xeff394dcff8a948eULL,0xddfc4b4cef07f5b0ULL,0x95f83d0a1fb69cd9ULL,0x4abdaf101564f98eULL,0xbb764c4ca7a4440fULL,0x9d6d1ad41abe37f1ULL,0xea53df5fd18d5513ULL,0x84c86189216dc5edULL,0x92746b9be2f8552cULL,0x32fd3cf5b4e49bb4ULL,0xb7118682dbb66a77ULL,0x3fbc8c33221dc2a1ULL,0xe4d5e82392a40515ULL,0xfabaf3feaa5334aULL,0x8f05b1163ba6832dULL,0x29cb4d87f2a7400eULL,0xb2c71d5bca9023f8ULL,0x743e20e9ef511012ULL,0xdf78e4b2bd342cf6ULL,0x914da9246b255416ULL,0x8bab8eefb6409c1aULL,0x1ad089b6c2f7548eULL,0xae9672aba3d0c320ULL,0xa184ac2473b529b1ULL,0xda3c0f568cc4f3e8ULL,0xc9e5d72d90a2741eULL,0x8865899617fb1871ULL,0x7e2fa67c7a658892ULL,0xaa7eebfb9df9de8dULL,0xddbb901b98feeab7ULL,0xd51ea6fa85785631ULL,0x552a74227f3ea565ULL,0x8533285c936b35deULL,0xd53a88958f87275fULL,0xa67ff273b8460356ULL,0x8a892abaf368f137ULL,0xd01fef10a657842cULL,0x2d2b7569b0432d85ULL,0x8213f56a67f6b29bULL,0x9c3b29620e29fc73ULL,0xa298f2c501f45f42ULL,0x8349f3ba91b47b8fULL,0xcb3f2f7642717713ULL,0x241c70a936219a73ULL,0xfe0efb53d30dd4d7ULL,0xed238cd383aa0110ULL,0x9ec95d1463e8a506ULL,0xf4363804324a40aaULL,0xc67bb4597ce2ce48ULL,0xb143c6053edcd0d5ULL,0xf81aa16fdc1b81daULL,0xdd94b7868e94050aULL,0x9b10a4e5e9913128ULL,0xca7cf2b4191c8326ULL,0xc1d4ce1f63f57d72ULL,0xfd1c2f611f63a3f0ULL,0xf24a01a73cf2dccfULL,0xbc633b39673c8cecULL,0x976e41088617ca01ULL,0xd5be0503e085d813ULL,0xbd49d14aa79dbc82ULL,0x4b2d8644d8a74e18ULL,0xec9c459d51852ba2ULL,0xddf8e7d60ed1219eULL,0x93e1ab8252f33b45ULL,0xcabb90e5c942b503ULL,0xb8da1662e7b00a17ULL,0x3d6a751f3b936243ULL,0xe7109bfba19c0c9dULL,0xcc512670a783ad4ULL,0x906a617d450187e2ULL,0x27fb2b80668b24c5ULL,0xb484f9dc9641e9daULL,0xb1f9f660802dedf6ULL,0xe1a63853bbd26451ULL,0x5e7873f8a0396973ULL,0x8d07e33455637eb2ULL,0xdb0b487b6423e1e8ULL,0xb049dc016abc5e5fULL,0x91ce1a9a3d2cda62ULL,0xdc5c5301c56b75f7ULL,0x7641a140cc7810fbULL,0x89b9b3e11b6329baULL,0xa9e904c87fcb0a9dULL,0xac2820d9623bf429ULL,0x546345fa9fbdcd44ULL,0xd732290fbacaf133ULL,0xa97c177947ad4095ULL,0x867f59a9d4bed6c0ULL,0x49ed8eabcccc485dULL,0xa81f301449ee8c70ULL,0x5c68f256bfff5a74ULL,0xd226fc195c6a2f8cULL,0x73832eec6fff3111ULL,0x83585d8fd9c25db7ULL,0xc831fd53c5ff7eabULL,0xa42e74f3d032f525ULL,0xba3e7ca8b77f5e55ULL,0xcd3a1230c43fb26fULL,0x28ce1bd2e55f35ebULL,0x80444b5e7aa7cf85ULL,0x7980d163cf5b81b3ULL,0xa0555e361951c366ULL,0xd7e105bcc332621fULL,0xc86ab5c39fa63440ULL,0x8dd9472bf3fefaa7ULL,0xfa856334878fc150ULL,0xb14f98f6f0feb951ULL,0x9c935e00d4b9d8d2ULL,0x6ed1bf9a569f33d3ULL,0xc3b8358109e84f07ULL,0xa862f80ec4700c8ULL,0xf4a642e14c6262c8ULL,0xcd27bb612758c0faULL,0x98e7e9cccfbd7dbdULL,0x8038d51cb897789cULL,0xbf21e44003acdd2cULL,0xe0470a63e6bd56c3ULL,0xeeea5d5004981478ULL,0x1858ccfce06cac74ULL,0x95527a5202df0ccbULL,0xf37801e0c43ebc8ULL,0xbaa718e68396cffdULL,0xd30560258f54e6baULL,0xe950df20247c83fdULL,0x47c6b82ef32a2069ULL,0x91d28b7416cdd27eULL,0x4cdc331d57fa5441ULL,0xb6472e511c81471dULL,0xe0133fe4adf8e952ULL,0xe3d8f9e563a198e5ULL,0x58180fddd97723a6ULL,0x8e679c2f5e44ff8fULL,0x570f09eaa7ea7648ULL};

static const uint64_t P10[20]={1ULL,10ULL,100ULL,1000ULL,10000ULL,100000ULL,1000000ULL,10000000ULL,100000000ULL,1000000000ULL,10000000000ULL,100000000000ULL,1000000000000ULL,10000000000000ULL,100000000000000ULL,1000000000000000ULL,10000000000000000ULL,100000000000000000ULL,1000000000000000000ULL,0};
static inline uint64_t rd(const uint8_t *s){ uint64_t w; __builtin_memcpy(&w,s,8); return w; }
static inline uint64_t nondig(uint64_t t){ return ((t+0x7676767676767676ULL)|t)&0x8080808080808080ULL; }
static inline uint64_t conv8(uint64_t t){ t=((t*0xA01)>>8)&0x00FF00FF00FF00FFULL; t=((t*0x640001)>>16)&0x0000FFFF0000FFFFULL; return (t*0x271000000001ULL)>>32; }
static inline int ndig(uint64_t t){ uint64_t m=nondig(t); return m? __builtin_ctzll(m)>>3 : 8; }
static inline int delim(unsigned c){ const uint64_t LO=(1ULL<<0)|(1ULL<<9)|(1ULL<<10)|(1ULL<<13)|(1ULL<<32)|(1ULL<<44), HI=(1ULL<<29)|(1ULL<<61);
  uint64_t m = LO ^ ((LO^HI) & (0-(uint64_t)((c>>6)&1))); return (int)((m>>(c&63)) & 1) & (c<128); }
// Mask-driven, branch-free number assembly (see research/simd/NOTES.md, round 3).
static inline uint64_t ldr(const uint8_t *s, int64_t end, int L){ // L<=8 digits ending at end, right-aligned; 0 if L==0
  uint64_t w=rd(s+end-8)^0x3030303030303030ULL; uint64_t keep = L ? ~0ULL<<(64-8*L) : 0; return conv8(w&keep); }
static inline int num(const uint8_t *s, int64_t p, int64_t *r){
  __m512i w=_mm512_loadu_si512(s+p);
  uint64_t dg=_mm512_cmplt_epu8_mask(_mm512_sub_epi8(w,_mm512_set1_epi8('0')),_mm512_set1_epi8(10));
  uint64_t dot=_mm512_cmpeq_epi8_mask(w,_mm512_set1_epi8('.'));
  int nb = s[p]=='-';
  uint64_t body = dg|dot|(uint64_t)nb;           // bytes that may belong to the number
  int len = __builtin_ctzll(~body);             // token length (stops at first other byte)
  uint64_t dm = dot & ((1ULL<<len)-1);
  int hasdot = dm!=0; int dp = hasdot ? __builtin_ctzll(dm) : len;   // dot position (or end)
  int ni = dp-nb, nf = hasdot ? len-dp-1 : 0;
  int64_t e = p+len;
  // independent right-aligned loads
  uint64_t f_lo = ldr(s, e, nf<8?nf:8);
  int nfh = nf>8 ? nf-8 : 0;
  uint64_t f_hi = ldr(s, e-8, nfh<8?nfh:8);
  uint64_t iv = ldr(s, p+dp, ni<8?ni:8);
  uint64_t v = (iv*P10[nf] + f_hi*P10[nf<8?nf:8]) + f_lo;
  unsigned ec = s[e];
  int bad = (ni<1) | (ni>7) | (nfh>8) | (ni+nf>19) | (hasdot & (nf<1)) | ((ni>1)&(s[p+nb]=='0')) | (dm & (dm-1) ? 1:0) | !delim(ec) | (len>=63);
  if(__builtin_expect(bad,0)) return -20;
  if(!hasdot){ r[0]=(7LL<<56)|p; r[1]=nb?-(int64_t)v:(int64_t)v; if(!v&&nb){r[0]|=2LL<<48; r[1]=1LL<<63;} return 0; }
  uint64_t sign=(uint64_t)nb<<63; int q=-nf;
  if(__builtin_expect(!v,0)){ r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=sign; return 0; }
  int lz=__builtin_clzll(v); uint64_t wn=v<<lz; uint64_t hi5=P5[(q+342)*2];
  unsigned __int128 pr=(unsigned __int128)wn*hi5; uint64_t fl=(uint64_t)pr, fh=pr>>64;
  if(__builtin_expect((fh&511)==511,0)){ uint64_t sp=(uint64_t)(((unsigned __int128)wn*P5[(q+342)*2+1])>>64); fl+=sp; if(fl<sp) fh++; }
  int upper=fh>>63; uint64_t mant=fh>>(upper+9); int64_t pw=((q*217706)>>16)+1086+upper-lz;
  if(__builtin_expect((pw<1) | (fl<2 && q>=-4 && (mant&3)==1),0)) return -31;
  mant=(mant+(mant&1))>>1; pw += mant>>53; mant &= ((1ULL<<52)-1);
  r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=mant|((uint64_t)pw<<52)|sign; return 0;
}


#include <stdlib.h>
// general number: strict JSON grammar, any length; Eisel-Lemire when <=19 significant digits, strtod otherwise.
static int el(uint64_t V, int64_t q, uint64_t sign, uint64_t *out){
  if(!V){ *out=sign; return 1; }
  if(q< -342 || q>308) return 0;
  int lz=__builtin_clzll(V); uint64_t wn=V<<lz;
  unsigned __int128 pr=(unsigned __int128)wn*P5[(q+342)*2]; uint64_t fl=(uint64_t)pr, fh=pr>>64;
  if((fh&511)==511){ uint64_t sp=(uint64_t)(((unsigned __int128)wn*P5[(q+342)*2+1])>>64); fl+=sp; if(fl<sp) fh++; if(fl+1==0 && (fh&511)==511) return 0; }
  int upper=fh>>63; uint64_t mant=fh>>(upper+9); int64_t pw=((q*217706)>>16)+1086+upper-lz;
  if((pw<1) | (fl<=1 && q>=-4 && q<=23 && (mant&3)==1)) return 0;
  mant=(mant+(mant&1))>>1; if(mant>>53){ mant=1ULL<<52; pw++; } mant &= ((1ULL<<52)-1);
  if(pw>=2047) return 0;
  *out=mant|((uint64_t)pw<<52)|sign; return 1;
}
static __attribute__((noinline)) int numslow(const uint8_t *s, int64_t p, int64_t *r){
  int64_t i=p; int neg=0; if(s[i]=='-'){neg=1;i++;}
  if(s[i]<'0'||s[i]>'9') return -20;
  uint64_t V=0; int nd=0, drop=0; int64_t st=i;
  if(s[i]=='0'){ i++; if(s[i]>='0'&&s[i]<='9') return -20; } else while(s[i]>='0'&&s[i]<='9'){ if(nd<19){V=V*10+(s[i]-'0'); nd+=(V!=0);} else drop++; i++; }
  int isf=0; int64_t ex=drop;
  if(s[i]=='.'){ isf=1; i++; if(s[i]<'0'||s[i]>'9') return -20; while(s[i]>='0'&&s[i]<='9'){ if(nd<19){V=V*10+(s[i]-'0'); nd+=(V!=0); ex--;} else drop++; i++; } }
  if(s[i]=='e'||s[i]=='E'){ isf=1; i++; int en=0; if(s[i]=='+'||s[i]=='-'){ en=s[i]=='-'; i++; } if(s[i]<'0'||s[i]>'9') return -20;
    int64_t e=0; while(s[i]>='0'&&s[i]<='9'){ if(e<100000) e=e*10+(s[i]-'0'); i++; } ex+= en? -e : e; }
  if(!delim(s[i])) return -20;
  if(!isf && !drop){ if(!neg && V<=(uint64_t)INT64_MAX){ r[0]=(7LL<<56)|p; r[1]=(int64_t)V; return 0; }
                     if(neg && V<=(uint64_t)INT64_MAX+1){ if(!V){ r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=1LL<<63; return 0; } r[0]=(7LL<<56)|p; r[1]=-(int64_t)V; return 0; } }
  uint64_t bits;
  if(drop || !el(V,ex,(uint64_t)neg<<63,&bits)){ char buf[512]; int64_t L=i-p; if(L>=511) return -21; for(int64_t k=0;k<L;k++) buf[k]=s[p+k]; buf[L]=0; double d=strtod(buf,0); __builtin_memcpy(&bits,&d,8); if((bits&0x7ff0000000000000ULL)==0x7ff0000000000000ULL) return -21; }
  r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=bits; (void)st; return 0;
}

static inline __m512i tz8z(__m512i x);

// write (word0,value) pairs for the good lanes with 16-byte stores instead of two 8-lane scatters
static inline __attribute__((always_inline)) void put8(__mmask8 good, int64_t *const *R, __m512i r0, __m512i val){
  int64_t T[16] __attribute__((aligned(64)));
  _mm512_store_si512(T,_mm512_unpacklo_epi64(r0,val)); _mm512_store_si512(T+8,_mm512_unpackhi_epi64(r0,val));
  if(good==0xFF){
    _mm_storeu_si128((__m128i*)R[0],_mm_load_si128((const __m128i*)(T+0)));  _mm_storeu_si128((__m128i*)R[1],_mm_load_si128((const __m128i*)(T+8)));
    _mm_storeu_si128((__m128i*)R[2],_mm_load_si128((const __m128i*)(T+2)));  _mm_storeu_si128((__m128i*)R[3],_mm_load_si128((const __m128i*)(T+10)));
    _mm_storeu_si128((__m128i*)R[4],_mm_load_si128((const __m128i*)(T+4)));  _mm_storeu_si128((__m128i*)R[5],_mm_load_si128((const __m128i*)(T+12)));
    _mm_storeu_si128((__m128i*)R[6],_mm_load_si128((const __m128i*)(T+6)));  _mm_storeu_si128((__m128i*)R[7],_mm_load_si128((const __m128i*)(T+14)));
  } else { unsigned m=good; while(m){ int k=__builtin_ctz(m); m&=m-1; _mm_storeu_si128((__m128i*)R[k],_mm_load_si128((const __m128i*)(T+(k&1)*8+(k&~1)))); } }
}
#include "long8p.h"
#define NB 64
// Stage-interleaved batch conversion of NB numbers: each stage runs for all lanes before the next,
// so the per-number dependency chains overlap (ILP across numbers instead of across ROB-limited loop iterations).
static inline int numlong(const uint8_t *s, const int64_t *P, int64_t *const *R, int n){
  int64_t XP[NB+8]; int64_t *XR[NB+8]; int nx=0;
  uint64_t w0[NB],w1[NB],w2[NB]; int nb[NB],n0[NB],n1[NB],n2[NB],hd[NB],bad=0,bk[NB]; uint64_t v[NB] __attribute__((aligned(64)));
  for(int k=0;k<n;k++){ nb[k]=s[P[k]]=='-'; w0[k]=rd(s+P[k]+nb[k]); }
  for(int k=0;k<n;k++){ uint64_t t=w0[k]^0x3030303030303030ULL; n0[k]=ndig(t); int li=n0[k]==8; w1[k]=rd(s+P[k]+nb[k]+n0[k]+1-li); w2[k]=rd(s+P[k]+nb[k]+n0[k]+9-li);
    hd[k]=((w0[k]>>(8*(n0[k]&7)))&255)=='.'; }
  uint64_t A0[NB] __attribute__((aligned(64))), A1[NB] __attribute__((aligned(64))), A2[NB] __attribute__((aligned(64)));
  uint64_t M0[NB] __attribute__((aligned(64))), M1[NB] __attribute__((aligned(64)));
  int n8=(n+7)&~7; for(int k=n;k<n8;k++){ A0[k]=A1[k]=A2[k]=0; M0[k]=M1[k]=0; }
  for(int k=0;k<n;k++){ uint64_t t0=w0[k]^0x3030303030303030ULL, t1=w1[k]^0x3030303030303030ULL, t2=w2[k]^0x3030303030303030ULL;
    int a=n0[k], b1=ndig(t1), b2= b1==8 ? ndig(t2) : 0;
    int cont = hd[k] | (a==8);                 // second/third qwords continue the digits (fraction, or a long integer)
    int nd2 = cont ? b1+b2 : 0;                // digits after the first group
    int nf = hd[k] ? nd2 : 0;                  // fraction digits (decimal exponent)
    A0[k]= a ? t0<<(64-8*a) : 0;
    A1[k]= cont ? (b1==8? t1 : (b1? t1<<(64-8*b1) : 0)) : 0;
    A2[k]= cont ? (t2<<(63-8*b2))<<1 : 0;
    M0[k]=P10[nd2]; M1[k]=P10[b2];
    unsigned ec = cont ? (b1==8 ? (w2[k]>>(8*b2))&255 : (w1[k]>>(8*b1))&255) : (w0[k]>>(8*a))&255;
    bk[k] = (a==0)|(b2>=8)|(hd[k]&(b1==0))|((a>1)&((w0[k]&255)=='0'))|!delim(ec)|(a+nd2>19); bad|=bk[k];
    n1[k]=nf; }
  { const __m512i K1=_mm512_set1_epi16(0x010A), K2=_mm512_set1_epi32(0x00010064), K4=_mm512_set1_epi64(10000);
    #define CV8(X) ({ __m512i _x=_mm512_madd_epi16(_mm512_maddubs_epi16((X),K1),K2); _mm512_add_epi64(_mm512_mul_epu32(_x,K4),_mm512_srli_epi64(_x,32)); })
    for(int j=0;j<n8;j+=8){
    __m512i i0=CV8(_mm512_load_si512(A0+j)), f1=CV8(_mm512_load_si512(A1+j)), f2=CV8(_mm512_load_si512(A2+j));
    __m512i V=_mm512_add_epi64(_mm512_add_epi64(_mm512_mullo_epi64(i0,_mm512_load_si512(M0+j)), _mm512_mullo_epi64(f1,_mm512_load_si512(M1+j))), f2);
    _mm512_storeu_si512(v+j,V); } }
  for(int k=0;k<n;k++){ int64_t *r=R[k]; uint64_t V=v[k]; int64_t p=P[k];
    if(__builtin_expect(bad,0) && bk[k]){ XP[nx]=p; XR[nx]=r; nx++; continue; }
    if(!hd[k]){ if(__builtin_expect(V>(uint64_t)INT64_MAX+nb[k],0)){ int e=numslow(s,p,r); if(e) return e; continue; }
      r[0]=(7LL<<56)|p; r[1]=nb[k]?-(int64_t)V:(int64_t)V; if(!V&&nb[k]){r[0]|=2LL<<48; r[1]=1LL<<63;} continue; }
    uint64_t sign=(uint64_t)nb[k]<<63; int q=-n1[k];
    if(!V){ r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=sign; continue; }
    int lz=__builtin_clzll(V); uint64_t wn=V<<lz; uint64_t hi5=P5[(q+342)*2];
    unsigned __int128 pr=(unsigned __int128)wn*hi5; uint64_t fl=(uint64_t)pr, fh=pr>>64;
    if(__builtin_expect((fh&511)==511,0)){ uint64_t sp=(uint64_t)(((unsigned __int128)wn*P5[(q+342)*2+1])>>64); fl+=sp; if(fl<sp) fh++; }
    int upper=fh>>63; uint64_t mant=fh>>(upper+9); int64_t pw=((q*217706)>>16)+1086+upper-lz;
    if(__builtin_expect((pw<1) | (fl<2 && q>=-4 && (mant&3)==1),0)){ int e=numslow(s,p,r); if(e) return e; continue; }
    mant=(mant+(mant&1))>>1; pw += mant>>53; mant &= ((1ULL<<52)-1);
    r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=mant|((uint64_t)pw<<52)|sign; }
  for(int j=0;j<nx;j+=8){ int m=nx-j; __mmask8 live=(__mmask8)(m>=8?0xFF:((1u<<m)-1));
    __mmask8 f=long8(s,XP+j,XR+j,live);
    while(f){ int k=__builtin_ctz(f); f&=f-1; int e=numslow(s,XP[j+k],XR[j+k]); if(e) return e; } }
  return 0;
}

static inline uint64_t dotm(uint64_t t){ uint64_t z=t^0x1E1E1E1E1E1E1E1EULL; return ~(((z&0x7F7F7F7F7F7F7F7FULL)+0x7F7F7F7F7F7F7F7FULL)|z)&0x8080808080808080ULL; }
static inline int tz8(uint64_t x){ return __builtin_popcountll((x&-x)-1)>>3; }
static inline uint64_t lowb(int c){ return c<=0? 0 : (c>=8? ~0ULL : ~0ULL>>(64-8*c)); }
static inline int dl(uint64_t c){ const uint64_t LO=(1ULL<<9)|(1ULL<<10)|(1ULL<<13)|(1ULL<<32)|(1ULL<<44), HI=(1ULL<<29)|(1ULL<<61);
  return (int)((c<64 ? LO>>c : (c<128? HI>>(c-64) : 0))&1); }
static inline int fin(int64_t *r, int64_t p, uint64_t V, int nf, int neg){   // 0 ok, 1 needs slow path
  if(!nf){ if(V>(uint64_t)INT64_MAX+neg) return 1; r[0]=(7LL<<56)|p; r[1]=neg?-(int64_t)V:(int64_t)V; if(!V&&neg){r[0]|=2LL<<48; r[1]=1LL<<63;} return 0; }
  uint64_t sign=(uint64_t)neg<<63; int q=-nf;
  if(!V){ r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=sign; return 0; }
  int lz=__builtin_clzll(V); uint64_t wn=V<<lz;
  unsigned __int128 pr=(unsigned __int128)wn*P5[(q+342)*2]; uint64_t fl=(uint64_t)pr, fh=pr>>64;
  if(__builtin_expect((fh&511)==511,0)) return 1;
  int upper=fh>>63; uint64_t mant=fh>>(upper+9); int64_t pw=((q*217706)>>16)+1086+upper-lz;
  if(__builtin_expect((pw<1) | (fl<2 && q>=-4 && (mant&3)==1),0)) return 1;
  mant=(mant+(mant&1))>>1; pw += mant>>53; mant &= ((1ULL<<52)-1);
  r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=mant|((uint64_t)pw<<52)|sign; return 0;
}
// Short lane: whole token (after sign) within one qword. The dot is deleted by blending the qword with itself
// shifted up one byte below the dot; one right-align shift and one 8-digit reduction give the value.
static inline __m512i tz8z(__m512i x){ return _mm512_srli_epi64(_mm512_popcnt_epi64(_mm512_add_epi64(_mm512_and_si512(x,_mm512_sub_epi64(_mm512_setzero_si512(),x)),_mm512_set1_epi64(-1))),3); }
// AVX-512 short lane, 8 numbers: returns the lanes it could not decide (go to numlong); writes the rest.
static inline __attribute__((always_inline)) __mmask8 short8(const uint8_t *s, const int64_t *P, int64_t *const *R, __mmask8 live){
  const __m512i FF=_mm512_set1_epi64(255), ONE=_mm512_set1_epi64(1), C64=_mm512_set1_epi64(64), Z=_mm512_setzero_si512(), M1=_mm512_set1_epi64(-1);
  __m512i p=_mm512_maskz_loadu_epi64(live,P);
  __m512i g0=_mm512_mask_i64gather_epi64(Z,live,p,(const void*)s,1);
  __m512i g1=_mm512_mask_i64gather_epi64(Z,live,_mm512_add_epi64(p,_mm512_set1_epi64(8)),(const void*)s,1);
  __mmask8 kneg=_mm512_cmpeq_epi64_mask(_mm512_and_si512(g0,FF),_mm512_set1_epi64('-'));
  __m512i sh=_mm512_maskz_mov_epi64(kneg,_mm512_set1_epi64(8));
  __m512i w0=_mm512_shrdv_epi64(g0,g1,sh);                  // token bytes after the sign
  __m512i c9=_mm512_and_si512(_mm512_srlv_epi64(g1,sh),FF);  // token byte 8
  __m512i t=_mm512_xor_si512(w0,_mm512_set1_epi64(0x3030303030303030LL));
  __m512i z=_mm512_xor_si512(t,_mm512_set1_epi64(0x1E1E1E1E1E1E1E1ELL));
  const __m512i H=_mm512_set1_epi64((long long)0x8080808080808080ULL), L7=_mm512_set1_epi64(0x7F7F7F7F7F7F7F7FLL);
  __m512i dm=_mm512_andnot_si512(_mm512_or_si512(_mm512_add_epi64(_mm512_and_si512(z,L7),L7),z),H);           // dot bytes
  __m512i nd=_mm512_and_si512(_mm512_or_si512(_mm512_add_epi64(t,_mm512_set1_epi64(0x7676767676767676LL)),t),H); // non-digits
  __m512i len=tz8z(_mm512_andnot_si512(dm,nd));
  __m512i len8=_mm512_slli_epi64(len,3);
  __mmask8 full=_mm512_cmpeq_epi64_mask(len,_mm512_set1_epi64(8));
  __m512i term=_mm512_mask_mov_epi64(_mm512_and_si512(_mm512_srlv_epi64(w0,len8),FF),full,c9);
  __m512i lowlen=_mm512_srlv_epi64(M1,_mm512_sub_epi64(C64,len8));
  __m512i dk=_mm512_and_si512(dm,lowlen);
  __mmask8 hasd=_mm512_test_epi64_mask(dk,dk);
  __m512i dp=tz8z(dk);
  __m512i lo=_mm512_maskz_mov_epi64(hasd,_mm512_srlv_epi64(M1,_mm512_sub_epi64(_mm512_set1_epi64(56),_mm512_slli_epi64(dp,3))));
  __m512i t2=_mm512_ternarylogic_epi64(lo,_mm512_slli_epi64(t,8),t,0xCA);   // lo ? (t<<8) : t
  __m512i A=_mm512_sllv_epi64(t2,_mm512_sub_epi64(C64,len8));
  __m512i intd=_mm512_mask_mov_epi64(len,hasd,dp);
  __m512i nf=_mm512_maskz_sub_epi64(hasd,_mm512_sub_epi64(len,dp),ONE);
  const __m512i DLO=_mm512_set1_epi64((1LL<<9)|(1LL<<10)|(1LL<<13)|(1LL<<32)|(1LL<<44)), DHI=_mm512_set1_epi64((1LL<<29)|(1LL<<61));
  __m512i dbit=_mm512_or_si512(_mm512_srlv_epi64(DLO,term),_mm512_srlv_epi64(DHI,_mm512_sub_epi64(term,C64)));
  __mmask8 good = _mm512_test_epi64_mask(dbit,ONE) & _mm512_cmplt_epu64_mask(term,_mm512_set1_epi64(128))
     & _mm512_testn_epi64_mask(dk,_mm512_add_epi64(dk,M1))            // at most one dot
     & _mm512_cmpge_epu64_mask(intd,ONE)
     & ~(hasd & _mm512_cmpge_epi64_mask(dp,_mm512_sub_epi64(len,ONE)))   // digit after the dot
     & ~(_mm512_cmpgt_epu64_mask(intd,ONE) & _mm512_cmpeq_epi64_mask(_mm512_and_si512(w0,FF),_mm512_set1_epi64('0')))
     & live;
  const __m512i K1=_mm512_set1_epi16(0x010A), K2=_mm512_set1_epi32(0x00010064), K4=_mm512_set1_epi64(10000);
  __m512i x=_mm512_madd_epi16(_mm512_maddubs_epi16(A,K1),K2);
  __m512i V=_mm512_add_epi64(_mm512_mul_epu32(x,K4),_mm512_srli_epi64(x,32));
  const __m512d P10D=_mm512_setr_pd(1e0,1e1,1e2,1e3,1e4,1e5,1e6,1e7);
  __m512d d=_mm512_setzero_pd(); if(hasd&live) d=_mm512_div_pd(_mm512_cvtepu64_pd(V),_mm512_permutexvar_pd(nf,P10D));   // exact operands: Clinger
  __m512i sign=_mm512_maskz_mov_epi64(kneg,_mm512_set1_epi64(INT64_MIN));
  __mmask8 kint=(__mmask8)~hasd, negz=kint&kneg&_mm512_testn_epi64_mask(V,V), asint=kint&~negz;
  __m512i val=_mm512_mask_mov_epi64(_mm512_or_si512(_mm512_castpd_si512(d),sign),asint,_mm512_mask_sub_epi64(V,kneg,Z,V));
  __m512i r0=_mm512_or_si512(_mm512_or_si512(p,_mm512_set1_epi64(7LL<<56)),_mm512_maskz_mov_epi64((__mmask8)~asint,_mm512_set1_epi64(2LL<<48)));
  __m512i rp=_mm512_maskz_loadu_epi64(live,(const void*)R);
  put8(good,R,r0,val);
  return live&~good;
}
// AVX-512 medium lane, 8 numbers: token (after sign) up to 16 bytes. Returns lanes it could not decide.
static inline __attribute__((always_inline)) __mmask8 med8(const uint8_t *s, const int64_t *P, int64_t *const *R, __mmask8 live, int *nwide){
  const __m512i FF=_mm512_set1_epi64(255), ONE=_mm512_set1_epi64(1), C64=_mm512_set1_epi64(64), Z=_mm512_setzero_si512(), M1=_mm512_set1_epi64(-1);
  const __m512i E8=_mm512_set1_epi64(8);
  __m512i p=_mm512_maskz_loadu_epi64(live,P);
  __m512i g0=_mm512_mask_i64gather_epi64(Z,live,p,(const void*)s,1);
  __m512i g1=_mm512_mask_i64gather_epi64(Z,live,_mm512_add_epi64(p,E8),(const void*)s,1);
  __m512i g2=_mm512_mask_i64gather_epi64(Z,live,_mm512_add_epi64(p,_mm512_set1_epi64(16)),(const void*)s,1);
  __mmask8 kneg=_mm512_cmpeq_epi64_mask(_mm512_and_si512(g0,FF),_mm512_set1_epi64('-'));
  __m512i sh=_mm512_maskz_mov_epi64(kneg,E8);
  __m512i w0=_mm512_shrdv_epi64(g0,g1,sh), w1=_mm512_shrdv_epi64(g1,g2,sh);
  __m512i c17=_mm512_and_si512(_mm512_srlv_epi64(g2,sh),FF);
  const __m512i X30=_mm512_set1_epi64(0x3030303030303030LL), X1E=_mm512_set1_epi64(0x1E1E1E1E1E1E1E1ELL);
  const __m512i H=_mm512_set1_epi64((long long)0x8080808080808080ULL), L7=_mm512_set1_epi64(0x7F7F7F7F7F7F7F7FLL), K76=_mm512_set1_epi64(0x7676767676767676LL);
  __m512i t0=_mm512_xor_si512(w0,X30), t1=_mm512_xor_si512(w1,X30);
  #define DOTM(T) ({ __m512i _z=_mm512_xor_si512((T),X1E); _mm512_andnot_si512(_mm512_or_si512(_mm512_add_epi64(_mm512_and_si512(_z,L7),L7),_z),H); })
  #define NOND(T) _mm512_and_si512(_mm512_or_si512(_mm512_add_epi64((T),K76),(T)),H)
  __m512i dm0=DOTM(t0), dm1=DOTM(t1);
  __m512i e0=tz8z(_mm512_andnot_si512(dm0,NOND(t0))), e1=tz8z(_mm512_andnot_si512(dm1,NOND(t1)));
  __mmask8 f0=_mm512_cmpeq_epi64_mask(e0,E8);
  __m512i len=_mm512_mask_add_epi64(e0,f0,e1,E8);
  __m512i L1=_mm512_maskz_mov_epi64(f0,e1);                                   // token bytes in w1
  __m512i term=_mm512_and_si512(_mm512_srlv_epi64(w0,_mm512_slli_epi64(e0,3)),FF);
  term=_mm512_mask_mov_epi64(term,f0,_mm512_and_si512(_mm512_srlv_epi64(w1,_mm512_slli_epi64(e1,3)),FF));
  term=_mm512_mask_mov_epi64(term,f0&_mm512_cmpeq_epi64_mask(e1,E8),c17);
  #define LOWB(C) _mm512_srlv_epi64(M1,_mm512_sub_epi64(C64,_mm512_slli_epi64((C),3)))   // C in 0..8
  __m512i dk0=_mm512_and_si512(dm0,LOWB(e0)), dk1=_mm512_and_si512(dm1,LOWB(L1));
  __mmask8 h0=_mm512_test_epi64_mask(dk0,dk0), h1=_mm512_test_epi64_mask(dk1,dk1), hasd=h0|h1;
  __m512i dp=_mm512_mask_add_epi64(tz8z(dk0),(__mmask8)~h0,tz8z(dk1),E8);   // valid when hasd
  __m512i dp1=_mm512_add_epi64(dp,ONE);
  __m512i lo0=_mm512_maskz_mov_epi64(hasd,LOWB(_mm512_min_epu64(dp1,E8)));
  __m512i lo1=_mm512_maskz_mov_epi64(hasd&_mm512_cmpgt_epu64_mask(dp1,E8),LOWB(_mm512_sub_epi64(dp1,E8)));
  __m512i r0=_mm512_ternarylogic_epi64(lo0,_mm512_slli_epi64(t0,8),t0,0xCA);
  __m512i r1=_mm512_ternarylogic_epi64(lo1,_mm512_shldi_epi64(t1,t0,8),t1,0xCA);
  // right-align the len token bytes to byte 15 of r1:r0
  __m512i k=_mm512_sub_epi64(_mm512_set1_epi64(16),len), k8=_mm512_slli_epi64(k,3);
  __mmask8 big=_mm512_cmpge_epu64_mask(k,E8);
  __m512i hi=_mm512_mask_mov_epi64(_mm512_shldv_epi64(r1,r0,k8),big,_mm512_sllv_epi64(r0,_mm512_sub_epi64(k8,C64)));
  __m512i lo=_mm512_maskz_mov_epi64((__mmask8)~big,_mm512_sllv_epi64(r0,k8));
  __m512i intd=_mm512_mask_mov_epi64(len,hasd,dp);
  __m512i nf=_mm512_maskz_sub_epi64(hasd,_mm512_sub_epi64(len,dp),ONE);
  const __m512i DLO=_mm512_set1_epi64((1LL<<9)|(1LL<<10)|(1LL<<13)|(1LL<<32)|(1LL<<44)), DHI=_mm512_set1_epi64((1LL<<29)|(1LL<<61));
  __m512i dbit=_mm512_or_si512(_mm512_srlv_epi64(DLO,term),_mm512_srlv_epi64(DHI,_mm512_sub_epi64(term,C64)));
  const __m512i K1=_mm512_set1_epi16(0x010A), K2=_mm512_set1_epi32(0x00010064), K4=_mm512_set1_epi64(10000);
  #define CV(X) ({ __m512i _x=_mm512_madd_epi16(_mm512_maddubs_epi16((X),K1),K2); _mm512_add_epi64(_mm512_mul_epu32(_x,K4),_mm512_srli_epi64(_x,32)); })
  __m512i V=_mm512_add_epi64(_mm512_mullo_epi64(CV(lo),_mm512_set1_epi64(100000000)),CV(hi));
  __mmask8 good = _mm512_test_epi64_mask(dbit,ONE) & _mm512_cmplt_epu64_mask(term,_mm512_set1_epi64(128))
     & ~(h0&h1) & _mm512_testn_epi64_mask(dk0,_mm512_add_epi64(dk0,M1)) & _mm512_testn_epi64_mask(dk1,_mm512_add_epi64(dk1,M1))
     & _mm512_cmpge_epu64_mask(intd,ONE)
     & ~(hasd & _mm512_cmpge_epi64_mask(dp,_mm512_sub_epi64(len,ONE)))
     & ~(_mm512_cmpgt_epu64_mask(intd,ONE) & _mm512_cmpeq_epi64_mask(_mm512_and_si512(w0,FF),_mm512_set1_epi64('0')))
     & ~(hasd & _mm512_cmpge_epu64_mask(V,_mm512_set1_epi64(1LL<<53)))      // Clinger needs exact V
     & live;
  const __m512d T0=_mm512_setr_pd(1e0,1e1,1e2,1e3,1e4,1e5,1e6,1e7), T1=_mm512_setr_pd(1e8,1e9,1e10,1e11,1e12,1e13,1e14,1e15);
  __m512d d=_mm512_setzero_pd(); if(hasd&live) d=_mm512_div_pd(_mm512_cvtepu64_pd(V),_mm512_permutex2var_pd(T0,nf,T1));
  __m512i sign=_mm512_maskz_mov_epi64(kneg,_mm512_set1_epi64(INT64_MIN));
  __mmask8 kint=(__mmask8)~hasd, negz=kint&kneg&_mm512_testn_epi64_mask(V,V), asint=kint&~negz;
  __m512i val=_mm512_mask_mov_epi64(_mm512_or_si512(_mm512_castpd_si512(d),sign),asint,_mm512_mask_sub_epi64(V,kneg,Z,V));
  __m512i rr0=_mm512_or_si512(_mm512_or_si512(p,_mm512_set1_epi64(7LL<<56)),_mm512_maskz_mov_epi64((__mmask8)~asint,_mm512_set1_epi64(2LL<<48)));
  __m512i rp=_mm512_maskz_loadu_epi64(live,(const void*)R);
  put8(good,R,rr0,val);
  *nwide=__builtin_popcount(_mm512_cmpgt_epu64_mask(len,E8)&live);
  return live&~good;
}
static int LONGISH=0;   // previous batch was mostly long numbers: skip the short lane
static inline int numbatch(const uint8_t *s, const int64_t *P, int64_t *const *R, int n){
  if(LONGISH){ int lc=0, z=0; for(int k=0;k<n;k++){ int64_t p=P[k]; uint64_t w=rd(s+p+9)^0x3030303030303030ULL; lc+=((nondig(w)&~dotm(w))==0);
      uint32_t h=(uint32_t)rd(s+p); h>>= 8*((h&255)=='-'); z+=(h&0xFFFF)==0x2E30; }
    LONGISH = 2*lc>n;
    if(4*z<=n) return numlong(s,P,R,n);
    for(int j=0;j<n;j+=8){ int m=n-j; __mmask8 live=(__mmask8)(m>=8?0xFF:((1u<<m)-1));   // "0.000ddd": long8 handles leading zeros
      __mmask8 f=long8(s,P+j,R+j,live);
      while(f){ int k=__builtin_ctz(f); f&=f-1; int e=numslow(s,P[j+k],R[j+k]); if(e) return e; } }
    return 0; }
  static int WIDE=0;
  int64_t MPb[NB+8]; int64_t *MRb[NB+8]; int nm=0;           // short-lane failures, compacted for the medium lane
  int64_t LP[NB+8]; int64_t *LR[NB+8]; int nl=0;
  const int64_t *MP=MPb; int64_t *const *MR=MRb;
  if(WIDE){ MP=P; MR=R; nm=n; }
  else for(int j=0;j<n;j+=8){ int m=n-j; __mmask8 live=(__mmask8)(m>=8?0xFF:((1u<<m)-1));
    __mmask8 f=short8(s,P+j,R+j,live);
    _mm512_storeu_si512(MPb+nm,_mm512_maskz_compress_epi64(f,_mm512_loadu_si512(P+j))); _mm512_storeu_si512(MRb+nm,_mm512_maskz_compress_epi64(f,_mm512_loadu_si512(R+j))); nm+=__builtin_popcount(f); }
  int wide=0;
  for(int j=0;j<nm;j+=8){ int m=nm-j; __mmask8 live=(__mmask8)(m>=8?0xFF:((1u<<m)-1)); int nw;
    __mmask8 f=med8(s,MP+j,MR+j,live,&nw); wide+=nw;
    _mm512_storeu_si512(LP+nl,_mm512_maskz_compress_epi64(f,_mm512_loadu_si512(MP+j))); _mm512_storeu_si512(LR+nl,_mm512_maskz_compress_epi64(f,_mm512_loadu_si512(MR+j))); nl+=__builtin_popcount(f); }
  WIDE = 2*(WIDE? wide : nm) > n; LONGISH = 2*nl > n;
  for(int j=0;j<nl;j+=8){ int m=nl-j; __mmask8 live=(__mmask8)(m>=8?0xFF:((1u<<m)-1));
    __mmask8 f=long8(s,LP+j,LR+j,live);
    while(f){ int k=__builtin_ctz(f); f&=f-1; int e=numslow(s,LP[j+k],LR[j+k]); if(e) return e; } }
  return 0;
}
static inline uint64_t below(int i);
static inline uint64_t below(int i){ return i>=64?~0ULL:(1ULL<<i)-1; }
#define TS 1
#define TL 2
#define O3 4
#define TLG 8
#define SUR 16
#define O2 32
#define TL1000 64
#define O4 64
#define TC 128
#define CARRY (TS|TL|TC)
static inline __m512i lut16(__m512i idx, const uint8_t t[16]){ return _mm512_shuffle_epi8(_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)t)), idx); }
static const uint8_t U1H[16]={TL,TL,TL,TL,TL,TL,TL,TL,TC,TC,TC,TC,TS|O2,TS,TS|O3|SUR,TS|TLG|TL1000|O4};
static const uint8_t U1L[16]={CARRY|O3|O2|O4,CARRY|O2,CARRY,CARRY,CARRY|TLG,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000|SUR,CARRY|TLG|TL1000,CARRY|TLG|TL1000};
static const uint8_t U2H[16]={TS,TS,TS,TS,TS,TS,TS,TS,TL|O2|TC|O3|TL1000|O4,TL|O2|TC|O3|TLG,TL|O2|TC|SUR|TLG,TL|O2|TC|SUR|TLG,TS,TS,TS,TS};
static inline __m512i prevN(__m512i in, __m512i pin, int n){ __m512i idx=_mm512_add_epi8(_mm512_set_epi8(63,62,61,60,59,58,57,56,55,54,53,52,51,50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,28,27,26,25,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0),_mm512_set1_epi8(64-n)); return _mm512_permutex2var_epi8(pin,idx,in); }
static inline __m512i utf8blk(__m512i in, __m512i pin){
  __m512i p1=prevN(in,pin,1), m=_mm512_set1_epi8(15);
  __m512i sc=_mm512_and_si512(_mm512_and_si512(lut16(_mm512_and_si512(_mm512_srli_epi16(p1,4),m),U1H), lut16(_mm512_and_si512(p1,m),U1L)), lut16(_mm512_and_si512(_mm512_srli_epi16(in,4),m),U2H));
  __m512i p2=prevN(in,pin,2), p3=prevN(in,pin,3);
  __m512i must=_mm512_or_si512(_mm512_subs_epu8(p2,_mm512_set1_epi8((char)(0xe0-0x80))),_mm512_subs_epu8(p3,_mm512_set1_epi8((char)(0xf0-0x80))));
  return _mm512_xor_si512(_mm512_and_si512(must,_mm512_set1_epi8((char)0x80)),sc);
}
// deferred UTF-8 validation (Keiser-Lemire lookup), run only if some byte >= 0x80.
// prev1..3 come from unaligned loads (ports 2/3) instead of permutes (port 5); relies on 64 zero padding bytes after L.
__attribute__((noinline)) static int utf8_check(const uint8_t *s, int64_t L){
  const __m512i UMAX=_mm512_set_epi8((char)0xbf,(char)0xdf,(char)0xef,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1);
  const __m512i T1H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1H)), T1L=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1L)), T2H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U2H));
  const __m512i m=_mm512_set1_epi8(15), ones=_mm512_set1_epi8(-1);
  __m512i w0=_mm512_loadu_si512(s);
  __m512i err=utf8blk(w0,_mm512_setzero_si512()), inc=_mm512_maskz_mov_epi8(_mm512_cmpgt_epu8_mask(w0,UMAX),ones);
  for(int64_t o=64; o<=L; o+=64){
    __m512i w=_mm512_loadu_si512(s+o);
    if(!_mm512_movepi8_mask(w)){ err=_mm512_or_si512(err,inc); inc=_mm512_setzero_si512(); continue; }
    __m512i p1=_mm512_loadu_si512(s+o-1), p2=_mm512_loadu_si512(s+o-2), p3=_mm512_loadu_si512(s+o-3);
    __m512i sc=_mm512_ternarylogic_epi32(_mm512_shuffle_epi8(T1H,_mm512_and_si512(_mm512_srli_epi16(p1,4),m)), _mm512_shuffle_epi8(T1L,_mm512_and_si512(p1,m)), _mm512_shuffle_epi8(T2H,_mm512_and_si512(_mm512_srli_epi16(w,4),m)),0x80);
    __m512i must=_mm512_or_si512(_mm512_subs_epu8(p2,_mm512_set1_epi8((char)(0xe0-0x80))),_mm512_subs_epu8(p3,_mm512_set1_epi8((char)(0xf0-0x80))));
    err=_mm512_ternarylogic_epi32(err,_mm512_and_si512(must,_mm512_set1_epi8((char)0x80)),sc,0xF6);   // err | (must80 ^ sc)
    inc=_mm512_maskz_mov_epi8(_mm512_cmpgt_epu8_mask(w,UMAX),ones);
  }
  err=_mm512_or_si512(err,inc);
  return _mm512_test_epi8_mask(err,err)!=0;
}


static inline uint64_t land(uint64_t X, uint64_t W, uint64_t *cin){   // next token start after each token end in X (skips whitespace W)
  unsigned long long r; unsigned char c=_addcarry_u64(0,(X<<1)|*cin,W,&r); *cin=(X>>63)|c; return r&~W; }
// escape validation for a block with escapes: valid escape chars, \u + 4 hex (carried across blocks), surrogate pairing (scalar, rare)
__attribute__((noinline)) static uint64_t escchk(const uint8_t *s, int64_t off, __m512i w, uint64_t esc, uint64_t *hpend, int64_t *needlow){
  static uint8_t ET[128] __attribute__((aligned(64))); static int init=0;
  if(!init){ for(int i=0;i<128;i++) ET[i]=0; const char *e="\"\\/bfnrtu"; for(;*e;e++) ET[(int)*e]|=1; for(int i='0';i<='9';i++) ET[i]|=2; for(int i='a';i<='f';i++) ET[i]|=2; for(int i='A';i<='F';i++) ET[i]|=2; init=1; }
  __m512i c=_mm512_maskz_permutex2var_epi8(~_mm512_movepi8_mask(w),_mm512_load_si512(ET),w,_mm512_load_si512(ET+64));
  uint64_t okesc=_mm512_test_epi8_mask(c,_mm512_set1_epi8(1)), hex=_mm512_test_epi8_mask(c,_mm512_set1_epi8(2));
  uint64_t U=esc&_mm512_cmpeq_epi8_mask(w,_mm512_set1_epi8('u'));
  uint64_t need=(U<<1)|(U<<2)|(U<<3)|(U<<4)|*hpend;
  uint64_t bad=(esc&~okesc)|(need&~hex);
  *hpend=(U>>63?15:0)|((U>>62)&1?7:0)|((U>>61)&1?3:0)|((U>>60)&1?1:0);
  while(U){ int i=__builtin_ctzll(U); U&=U-1; int64_t p=off+i;   // p is the 'u'; hex digits at p+1..p+4 (validated above, maybe in the next block)
    unsigned v=0; for(int k=1;k<=4;k++){ unsigned ch=s[p+k]; v=v*16+(ch<='9'?ch-'0':(ch|32)-'a'+10); }
    if(*needlow>=0){ if(p!=*needlow || v<0xDC00 || v>0xDFFF) bad|=1; *needlow=-1; continue; }
    if(v>=0xD800 && v<=0xDBFF){ *needlow=p+6; continue; }       // a high surrogate must be followed by \uDC00-\uDFFF
    if(v>=0xDC00 && v<=0xDFFF) bad|=1; }
  return bad; }
__attribute__((noinline)) static uint64_t surr(const uint8_t *s, int64_t off, uint64_t U, int64_t *needlow){
  uint64_t bad=0;
  while(U){ int i=__builtin_ctzll(U); U&=U-1; int64_t p=off+i;
    unsigned v=0; for(int k=1;k<=4;k++){ unsigned ch=s[p+k]; v=v*16+(ch<='9'?ch-'0':(ch|32)-'a'+10); }
    if(*needlow>=0){ if(p!=*needlow || v<0xDC00 || v>0xDFFF) bad|=1; *needlow=-1; continue; }
    if(v>=0xD800 && v<=0xDBFF){ *needlow=p+6; continue; }
    if(v>=0xDC00 && v<=0xDFFF) bad|=1; }
  return bad; }
static uint8_t ETT[128] __attribute__((aligned(64))); static int ett_init=0;
// ===== s60: stage 1 over batches of 8 blocks, masks held as qword lanes (lane k = block k) =====
// 8x8 bit transpose of every qword (gf2p8affine with the data as matrix), then a 3-stage vpermt2b
// butterfly so that plane j of all 8 blocks lands in one zmm (qword k = 64-bit mask of block k).
static uint8_t BF[3][8][64] __attribute__((aligned(64)));  // butterfly indices
static int bf_init=0;
static void bfinit(void){
  // element id = k*64 + q*8 + j  (block k, qword q, plane j); initial: vector k, byte q*8+j (after the tile transpose)
  int el[8][64], nx[8][64];
  for(int k=0;k<8;k++) for(int b=0;b<64;b++) el[k][b]=k*64+b;
  for(int s=0;s<3;s++){
    for(int o=0;o<8;o++){
      int pa=o, pb=o^(1<<s), lo= (o>>s)&1 ? pb : pa, hi= (o>>s)&1 ? pa : pb; // vpermt2b(a=vec lo, b=vec hi)
      (void)hi; int A_=o<pb?o:pb, B_=o<pb?pb:o;
      // candidate elements: those in A_ or B_ whose j bit s == (o>>s)&1
      int cand[64], nc=0;
      for(int src=0;src<2;src++){ int v= src?B_:A_; for(int b=0;b<64;b++){ int e=el[v][b], j=e&7; if(((j>>s)&1)==((o>>s)&1)) cand[nc++]=e; } }
      // order: final stage -> byte = k*8+q ; otherwise any fixed order (sort by id)
      for(int x=0;x<nc;x++) for(int y=x+1;y<nc;y++){
        int ex=cand[x], ey=cand[y], kx=ex>>6, qx=(ex>>3)&7, ky=ey>>6, qy=(ey>>3)&7;
        int key_x = s==2 ? kx*8+qx : ex, key_y = s==2 ? ky*8+qy : ey;
        if(key_y<key_x){ cand[x]=ey; cand[y]=ex; } }
      for(int b=0;b<64;b++){ int e=cand[b], f=-1;
        for(int bb=0;bb<64;bb++) if(el[A_][bb]==e){ f=bb; break; }
        if(f<0) for(int bb=0;bb<64;bb++) if(el[B_][bb]==e){ f=64+bb; break; }
        BF[s][o][b]=(uint8_t)f; nx[o][b]=e; }
      (void)lo;
    }
    for(int o=0;o<8;o++) for(int b=0;b<64;b++) el[o][b]=nx[o][b];
  }
  bf_init=1; }
static inline void bfly(__m512i v[8]){
  __m512i u[8];
  for(int s=0;s<3;s++){
    for(int o=0;o<8;o++){ int pb=o^(1<<s); int A_=o<pb?o:pb, B_=o<pb?pb:o;
      u[o]=_mm512_permutex2var_epi8(v[A_],_mm512_load_si512(BF[s][o]),v[B_]); }
    for(int o=0;o<8;o++) v[o]=u[o]; } }
// tile transpose: byte (8q+i) of the result = plane i of bytes 8q..8q+7, bit b = bit i of byte 8q+b
static inline __m512i tile(__m512i cls){
  const __m512i E=_mm512_set1_epi64(0x8040201008040201ULL);
  __m512i t=_mm512_gf2p8affine_epi64_epi8(E,cls,0);           // bit j <- byte 7-j : reversed
  const __m512i R=_mm512_set1_epi64(0x8040201008040201ULL);    // per-byte bit reversal
  return _mm512_gf2p8affine_epi64_epi8(t,R,0); }
// cross-lane helpers: lane k gets lane k-1 (lane 0 gets lane 7 of prev)
static inline __m512i lprev(__m512i x, __m512i prev){ return _mm512_alignr_epi64(x,prev,7); }
// 8-lane landing with carry lookahead
static inline __m512i land8(__m512i X, __m512i W, unsigned *cin){
  __m512i S0=_mm512_add_epi64(_mm512_slli_epi64(X,1),W);
  unsigned g=_mm512_cmplt_epu64_mask(S0,W), p=_mm512_cmpeq_epi64_mask(S0,_mm512_set1_epi64(-1)), xt=_mm512_movepi64_mask(X);
  unsigned G=g|xt, P=p&~G, A=G|P;
  unsigned C=(A+G+*cin)^A^G;          // bit k = carry into lane k, bit 8 = carry out
  *cin=(C>>8)&1;
  __m512i S=_mm512_mask_sub_epi64(S0,(__mmask8)C,S0,_mm512_set1_epi64(-1));
  return _mm512_andnot_si512(W,S); }
#include "land3.h"
#include "land2.h"
static int numbatch_int(const uint8_t *s, const int64_t *P, int64_t *const *R, int n, int staged);
#include "ev3jt.h"

// ===== integer-only lane over staged 16-byte windows (no gathers) =====
static uint64_t QWS[2*(NB+16)] __attribute__((aligned(64)));
static int INTSKIP=0;
static inline __attribute__((always_inline)) __mmask8 int8s(const uint64_t *W, const int64_t *P, int64_t *const *R, __mmask8 live){
  const __m512i A=_mm512_load_si512(W), B=_mm512_load_si512(W+8);
  const __m512i g0=_mm512_permutex2var_epi64(A,_mm512_setr_epi64(0,2,4,6,8,10,12,14),B), g1=_mm512_permutex2var_epi64(A,_mm512_setr_epi64(1,3,5,7,9,11,13,15),B);
  const __m512i X30=_mm512_set1_epi64(0x3030303030303030LL), H=_mm512_set1_epi64((long long)0x8080808080808080ULL), K76=_mm512_set1_epi64(0x7676767676767676LL);
  const __m512i E8=_mm512_set1_epi64(8), FF=_mm512_set1_epi64(255), ONE=_mm512_set1_epi64(1), C64=_mm512_set1_epi64(64);
  __m512i t0=_mm512_xor_si512(g0,X30), t1=_mm512_xor_si512(g1,X30);
  __m512i e0=tz8z(_mm512_and_si512(_mm512_or_si512(_mm512_add_epi64(t0,K76),t0),H)), e1=tz8z(_mm512_and_si512(_mm512_or_si512(_mm512_add_epi64(t1,K76),t1),H));
  __mmask8 f0=_mm512_cmpeq_epi64_mask(e0,E8);
  __m512i len=_mm512_mask_add_epi64(e0,f0,e1,E8);
  __m512i tr=_mm512_and_si512(_mm512_mask_srlv_epi64(_mm512_srlv_epi64(g0,_mm512_slli_epi64(e0,3)),f0,g1,_mm512_slli_epi64(e1,3)),FF);
  const __m512i DLO=_mm512_set1_epi64((1LL<<9)|(1LL<<10)|(1LL<<13)|(1LL<<32)|(1LL<<44)), DHI=_mm512_set1_epi64((1LL<<29)|(1LL<<61));
  __m512i dbit=_mm512_or_si512(_mm512_srlv_epi64(DLO,tr),_mm512_srlv_epi64(DHI,_mm512_sub_epi64(tr,C64)));
  __mmask8 good=_mm512_test_epi64_mask(dbit,ONE) & _mm512_cmplt_epu64_mask(tr,_mm512_set1_epi64(128));
  good &= ~(_mm512_testn_epi64_mask(t0,FF) & _mm512_cmpgt_epu64_mask(len,ONE));   // leading zero
  good &= _mm512_cmpgt_epu64_mask(len,_mm512_setzero_si512());
  __m512i k8=_mm512_slli_epi64(_mm512_sub_epi64(_mm512_set1_epi64(16),len),3);
  __mmask8 big=_mm512_cmpge_epu64_mask(k8,C64);
  __m512i hi=_mm512_mask_mov_epi64(_mm512_shldv_epi64(t1,t0,k8),big,_mm512_sllv_epi64(t0,_mm512_sub_epi64(k8,C64)));
  __m512i lo=_mm512_maskz_mov_epi64((__mmask8)~big,_mm512_sllv_epi64(t0,k8));
  const __m512i K1=_mm512_set1_epi16(0x010A), K2=_mm512_set1_epi32(0x00010064), K4=_mm512_set1_epi64(10000);
  #define CVI(X) ({ __m512i _x=_mm512_madd_epi16(_mm512_maddubs_epi16((X),K1),K2); _mm512_add_epi64(_mm512_mul_epu32(_x,K4),_mm512_srli_epi64(_x,32)); })
  __m512i V=_mm512_add_epi64(_mm512_mullo_epi64(CVI(lo),_mm512_set1_epi64(100000000)),CVI(hi));
  __m512i p=_mm512_maskz_loadu_epi64(live,P);
  good&=live;
  put8(good,R,_mm512_or_si512(p,_mm512_set1_epi64(7LL<<56)),V);
  return live&~good;
}
unsigned long TNB2; static int numbatch_int0(const uint8_t *s, const int64_t *P, int64_t *const *R, int n, int staged);
static int numbatch_int(const uint8_t *s, const int64_t *P, int64_t *const *R, int n, int staged){ unsigned long a=__rdtsc(); int e=numbatch_int0(s,P,R,n,staged); TNB2+=__rdtsc()-a; return e; }
static int numbatch_int0(const uint8_t *s, const int64_t *P, int64_t *const *R, int n, int staged){
  if(INTSKIP>0){ INTSKIP--; return numbatch(s,P,R,n); }
  int64_t FP[NB+8]; int64_t *FR[NB+8]; int nf=0;
  if(!staged) for(int k=0;k<n;k++) _mm_store_si128((__m128i*)(QWS+2*k),_mm_loadu_si128((const __m128i*)(s+P[k])));
  for(int j=0;j<n;j+=8){ int m=n-j; __mmask8 live=(__mmask8)(m>=8?0xFF:((1u<<m)-1));
    __mmask8 f=int8s(QWS+2*j,P+j,R+j,live);
    if(f){ _mm512_storeu_si512(FP+nf,_mm512_maskz_compress_epi64(f,_mm512_loadu_si512(P+j))); _mm512_storeu_si512(FR+nf,_mm512_maskz_compress_epi64(f,_mm512_loadu_si512(R+j))); nf+=__builtin_popcount(f); } }
  if(2*nf>n) INTSKIP=16;
  return nf ? numbatch(s,FP,FR,nf) : 0;
}
__attribute__((noinline)) static void scal(const uint8_t *s, int64_t end, const uint64_t *GEV, const uint64_t *GSC, const uint64_t *GPC, int64_t *tp, int64_t *st, size_t stl, int64_t *QP,
   int64_t *errp, int64_t *o_t, int64_t *o_d, int64_t *o_ss, int64_t *o_cc, int64_t *o_inc, uint64_t *o_bad, int *o_nq){
  int64_t cc=0, inc=2; uint64_t bad=0; int nq=0;
  { int64_t *T=tp, *S=st+2, *Se=st+stl-2, *ss=0; st[0]=-1; st[1]=0; int64_t **QRB=(int64_t**)(QP+2*NB); int64_t nb=(end>>6)+1;
  for(int64_t blk=0; blk<nb; blk++){
    uint64_t ev=GEV[blk], SC=GSC[blk], PC=GPC[blk]; int64_t off=blk<<6; const uint8_t *sb=s+off;
    if(__builtin_expect(ss!=0,0) && SC){ ss[1]=off+__builtin_ctzll(SC)-(ss[0]&0xFFFFFFFFFFFFFFLL); ss=0; }
    while(ev){
      int i=__builtin_ctzll(ev); ev&=ev-1; int c=sb[i];
      if(c=='"'){ bad|=(PC>>i)^cc; cc+=inc; uint64_t rest=SC&(-2ULL<<i);
        T[0]=(6LL<<56)|(off+i+1);
        if(__builtin_expect(!rest,0)){ ss=T; T+=2; continue; }
        T[1]=__builtin_ctzll(rest)-i-1; T+=2; continue; }
      if((c|32)==125){
        S-=2; int64_t so=S[0], pk=S[1]; if(__builtin_expect(so<0,0)){ *errp=-40; return; } bad|=cc|(inc^((unsigned)c>>5));
        T[0]=(inc<<57)|so; T[1]=0; tp[so]=((2*inc-1)<<56)|(T-tp); tp[so+1]=cc>>1; T+=2; cc=pk>>2; inc=pk&3; continue; }
      bad|=((PC>>i)^cc)|(inc&~cc);
      cc+=inc;
      if((c|32)==123){ if(S>Se) { *errp=71; return; }
        S[0]=T-tp; S[1]=(cc<<2)|inc; S+=2; cc=0; inc= c=='{' ? 1 : 2; T+=2; continue; }
      if(__builtin_expect((unsigned)(c-'0')<10u || c=='-',1)){
      _mm_storeu_si128((__m128i*)(QWS+2*nq),_mm_loadu_si128((const __m128i*)(sb+i)));
      QP[nq]=off+i; QRB[nq]=T; T+=2; if(++nq==NB){ int e=numbatch_int(s,QP,QRB,NB,1); if(e){ *errp=e; return; } nq=0; } continue; }
      if(c=='t'){ if((rd(sb+i)&0xFFFFFFFF)!=0x65757274 || !delim(sb[i+4])) { *errp=-10; return; } T[0]=(8LL<<56)|1; T[1]=0; T+=2; continue; }
      if(c=='f'){ if((rd(sb+i)&0xFFFFFFFFFFULL)!=0x65736c6166ULL || !delim(sb[i+5])) { *errp=-12; return; } T[0]=(8LL<<56); T[1]=0; T+=2; continue; }
      if(c=='n'){ if((rd(sb+i)&0xFFFFFFFF)!=0x6c6c756e || !delim(sb[i+4])) { *errp=-14; return; } T[0]=(9LL<<56); T[1]=0; T+=2; continue; }
      { *errp=-10; return; }
    }
  }
  *o_t=T-tp; *o_d=S-st-2; *o_ss= ss ? ss-tp : -1; *o_cc=cc; *o_inc=inc; *o_bad=bad; *o_nq=nq; }
}
static uint64_t GBUF[3<<18] __attribute__((aligned(64))); unsigned long TEV2; int64_t CC42; rr fl(const rs *src, rsm *stack, rsm *tape, int64_t L){
  const uint8_t *s=src->ptr; int64_t *st=stack->ptr, *tp=tape->ptr; size_t stl=stack->byte_len/8, tl=tape->byte_len/8;
  const uint64_t EVEN=0x5555555555555555ULL; uint64_t pe=0; int64_t t=0,d=0,sslot=-1, cc=0, inc=2; uint8_t tb[128] __attribute__((aligned(64)));
  uint64_t bad=0, hpend=0; int64_t needlow=-1; unsigned cA=1, cB=1, cC=0, c3=1|(1u<<9), pinb=0;
  __m512i uerr=_mm512_setzero_si512(), gbv=_mm512_setzero_si512(), scprev=_mm512_setzero_si512(); uint64_t gb=0;
  const __m512i T1H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1H)), T1L=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1L)), T2H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U2H)), m15=_mm512_set1_epi8(15);
  uint8_t zb[128]; memset(zb,0,64); memcpy(zb+64,s,64);
  int64_t QP[4*NB]; int64_t **QR=(int64_t**)(QP+2*NB); int nq=0;
  int64_t end=L-1;
  if(L<=0) return (rr){0,0,(uint64_t)-60};
  if((size_t)(2*L+2) > tl || stl < 1024) return (rr){71,0,0};
  if(!bf_init) bfinit();
  static uint8_t CT[128] __attribute__((aligned(64))); static int ct_init=0;
  if(!ct_init){ for(int i=0;i<128;i++) CT[i]= i<32 ? 128 : 0; CT['{']=1; CT['[']=1; CT['}']=CT[']']=2; CT[':']=4; CT[',']=8; CT[' ']|=16; CT['\t']|=16; CT['\n']|=16; CT['\r']|=16; CT['"']=32; CT['\\']=64; ct_init=1; }
  const __m512i CLO=_mm512_load_si512(CT), CHI=_mm512_load_si512(CT+64);
  if(!ett_init){ const char *e="\"\\/bfnrtu"; for(;*e;e++) ETT[(int)*e]|=1; for(int i='0';i<='9';i++) ETT[i]|=2; for(int i='a';i<='f';i++) ETT[i]|=2; for(int i='A';i<='F';i++) ETT[i]|=2; ett_init=1; }
  const __m512i ETL=_mm512_load_si512(ETT), ETH=_mm512_load_si512(ETT+64);
  uint64_t EVA[8] __attribute__((aligned(64))), SCA[8] __attribute__((aligned(64))), PCA[8] __attribute__((aligned(64)));
  int uhp=0;
  int64_t NEVT=0, NCONT=0; __m512i vNE=_mm512_setzero_si512(), vNC=_mm512_setzero_si512(); uint64_t *GEV=GBUF, *GSC=GBUF+(1<<18), *GPC=GBUF+(2<<18);
  for(int64_t base=0; base<=end; base+=512){
    __m512i P[8]; __mmask64 hiall=0; uint64_t HB[8] __attribute__((aligned(64)));
    __mmask64 lasthib=0;
    for(int k=0;k<8;k++){ int64_t xo=base+64*k; __m512i w;
      if(__builtin_expect(xo+64>L,0)){ if(xo<L){ w=_mm512_mask_loadu_epi8(_mm512_set1_epi8(' '),_bzhi_u64(~0ULL,L-xo),s+xo); _mm512_store_si512(tb,w); } else w=_mm512_set1_epi8(' '); }
      else w=_mm512_loadu_si512(s+xo);
      __mmask64 hib=_mm512_movepi8_mask(w); hiall|=hib; lasthib=hib; HB[k]=hib;
      P[k]=tile(_mm512_maskz_permutex2var_epi8(~hib,CLO,w,CHI)); }
    if(__builtin_expect(hiall!=0 || uhp,0)){   // UTF-8: only blocks with high bytes, or after a block ending in one
      __m512i hb=_mm512_load_si512(HB);
      unsigned tl=_mm512_test_epi64_mask(_mm512_srli_epi64(hb,61),_mm512_srli_epi64(hb,61));
      unsigned need=(_mm512_test_epi64_mask(hb,hb)|(tl<<1)|(unsigned)uhp)&0xFF;
      int64_t lim=end-base; need&=(lim>=448 ? 0xFF : (2u<<(lim>>6))-1);
      if(base>0 && base+512+64<=L){
        static uint8_t U1F[128] __attribute__((aligned(64))); static int u1f=0; if(!u1f){ for(int i=0;i<128;i++) U1F[i]=U1H[(i|128)>>4]&U1L[i&15]; u1f=1; }
        const __m512i U1A=_mm512_load_si512(U1F), U1B=_mm512_load_si512(U1F+64);   // interior batch: branch-free, all 8 blocks
        __m512i ue=_mm512_setzero_si512();
        #pragma clang loop unroll(full)
        for(int k=0;k<8;k++){ const uint8_t *pb=s+base+64*k; __m512i w=_mm512_loadu_si512(pb);
          __m512i p1=_mm512_loadu_si512(pb-1), p2=_mm512_loadu_si512(pb-2), p3=_mm512_loadu_si512(pb-3);
          __m512i f1=_mm512_mask_mov_epi8(_mm512_set1_epi8(TL),_mm512_movepi8_mask(p1),_mm512_permutex2var_epi8(U1A,p1,U1B));
          __m512i scx=_mm512_and_si512(f1, _mm512_shuffle_epi8(T2H,_mm512_and_si512(_mm512_srli_epi16(w,4),m15)));
          __m512i must=_mm512_or_si512(_mm512_subs_epu8(p2,_mm512_set1_epi8((char)(0xe0-0x80))),_mm512_subs_epu8(p3,_mm512_set1_epi8((char)(0xf0-0x80))));
          ue=_mm512_ternarylogic_epi32(ue,_mm512_and_si512(must,_mm512_set1_epi8((char)0x80)),scx,0xF6); }
        uerr=_mm512_or_si512(uerr,ue); need=0; }
      while(need){ int k=__builtin_ctz(need); need&=need-1; int64_t xo=base+64*k;
        const uint8_t *pb= xo ? s+xo : zb+64; __m512i w= xo+64>L ? _mm512_load_si512(tb) : _mm512_loadu_si512(s+xo);
        if(xo+64>L) w=_mm512_maskz_mov_epi8(_bzhi_u64(~0ULL,L-xo),w);   // padding beyond L is zero for the UTF check
        __m512i p1=_mm512_loadu_si512(pb-1), p2=_mm512_loadu_si512(pb-2), p3=_mm512_loadu_si512(pb-3);
        __m512i scx=_mm512_ternarylogic_epi32(_mm512_shuffle_epi8(T1H,_mm512_and_si512(_mm512_srli_epi16(p1,4),m15)), _mm512_shuffle_epi8(T1L,_mm512_and_si512(p1,m15)), _mm512_shuffle_epi8(T2H,_mm512_and_si512(_mm512_srli_epi16(w,4),m15)),0x80);
        __m512i must=_mm512_or_si512(_mm512_subs_epu8(p2,_mm512_set1_epi8((char)(0xe0-0x80))),_mm512_subs_epu8(p3,_mm512_set1_epi8((char)(0xf0-0x80))));
        uerr=_mm512_ternarylogic_epi32(uerr,_mm512_and_si512(must,_mm512_set1_epi8((char)0x80)),scx,0xF6); }
    }
    uhp=(lasthib>>61)!=0;   // a lead byte in the last 3 bytes: the next batch must be checked too
    bfly(P);   // P[j] = plane j : 0 open,1 close,2 colon,3 comma,4 ws,5 quote,6 bs,7 ctl
    __m512i opnR=P[0], cloR=P[1], colR=P[2], comR=P[3], ws=P[4], q=P[5], bs=P[6], ctl=P[7];
    __m512i esc=_mm512_setzero_si512();
    if(__builtin_expect(_mm512_test_epi64_mask(bs,bs) || pe,0)){
      uint64_t ES[8] __attribute__((aligned(64)));
      if(__builtin_expect(_mm512_cmpeq_epi64_mask(bs,_mm512_set1_epi64(-1))!=0,0)){   // a block of 64 backslashes: serial carries
        uint64_t BS[8] __attribute__((aligned(64))); _mm512_store_si512(BS,bs);
        for(int k=0;k<8;k++){ uint64_t b_=BS[k], e_=0;
          if(b_|pe){ uint64_t bsl=b_&~pe, fol=(bsl<<1)|pe, odd=bsl&~EVEN&~fol, sm=odd+bsl; pe=sm<odd; e_=(EVEN^(sm<<1))&fol; }
          ES[k]=e_; }
      } else {
        // lane-parallel odd-run escapes: a lane's carry-out does not depend on its carry-in unless the lane is all
        // backslashes, so pass 1 (carry-in 0) gives every carry-out, and pass 2 applies them one lane over.
        const __m512i EV=_mm512_set1_epi64(EVEN);
        __m512i odd0=_mm512_ternarylogic_epi64(bs,EV,_mm512_slli_epi64(bs,1),0x10);   // bs&~EVEN&~(bs<<1)
        __mmask8 co=_mm512_cmplt_epu64_mask(_mm512_add_epi64(odd0,bs),odd0);
        __mmask8 cin=(__mmask8)((co<<1)|(pe?1:0));
        __m512i pv=_mm512_maskz_mov_epi64(cin,_mm512_set1_epi64(1));
        __m512i bsl=_mm512_andnot_si512(pv,bs), fol=_mm512_or_si512(_mm512_slli_epi64(bsl,1),pv);
        __m512i odd=_mm512_ternarylogic_epi64(bsl,EV,fol,0x10);
        __m512i sm=_mm512_add_epi64(odd,bsl);
        pe=(co>>7)&1;
        _mm512_store_si512(ES,_mm512_and_si512(_mm512_xor_si512(EV,_mm512_slli_epi64(sm,1)),fol));
      }
      esc=_mm512_load_si512(ES);
      __mmask8 ne=_mm512_test_epi64_mask(esc,esc);
      // only lanes with escapes; \u hex digits past the block end are checked in place (rare), so lanes are independent
      int64_t lim=end-base; __mmask8 m=ne & (__mmask8)(lim>=448 ? 0xFF : (2u<<(lim>>6))-1);
      while(m){ int k=__builtin_ctz(m); m&=m-1; int64_t xo=base+64*k; uint64_t e_=ES[k];
        __m512i w= xo+64>L ? _mm512_load_si512(tb) : _mm512_loadu_si512(s+xo);
        __m512i c=_mm512_maskz_permutex2var_epi8(~_mm512_movepi8_mask(w),ETL,w,ETH);
        uint64_t okesc=_mm512_test_epi8_mask(c,_mm512_set1_epi8(1)), hex=_mm512_test_epi8_mask(c,_mm512_set1_epi8(2));
        uint64_t U=e_&_mm512_cmpeq_epi8_mask(w,_mm512_set1_epi8('u'));
        gb|=(e_&~okesc)|(((U<<1)|(U<<2)|(U<<3)|(U<<4))&~hex);
        if(__builtin_expect(U!=0,0)){ uint64_t h=U>>60; h=h|(h>>1)|(h>>2)|(h>>3);   // hex digits in the next block
          for(int j=0;j<4;j++) if((h>>j)&1){ unsigned ch=s[xo+64+j]; gb|= ch>=128 || !(ETT[ch]&2); }
          uint64_t isd=_mm512_cmpeq_epi8_mask(_mm512_or_si512(w,_mm512_set1_epi8(0x20)),_mm512_set1_epi8('d'));
          if(((U<<1)&isd) | (U>>63) | (uint64_t)(needlow>=0)) gb|=surr(s,xo,U,&needlow); } } }
    __m512i quote=_mm512_andnot_si512(esc,q);
    // in-string mask: prefix xor per lane, then parity scan across lanes
    __m512i ones=_mm512_set1_epi64(-1);
    __m512i pe0=_mm512_clmulepi64_epi128(quote,ones,0x00), pe1=_mm512_clmulepi64_epi128(quote,ones,0x01);
    __m512i insr=_mm512_unpacklo_epi64(pe0,pe1);
    unsigned par=_mm512_movepi64_mask(insr), x=par; x^=x<<1; x^=x<<2; x^=x<<4; x&=0xFF;   // inclusive scan
    unsigned flip=((x<<1)&0xFF) ^ (pinb?0xFF:0); pinb=((x>>7)&1)^pinb;
    __m512i ins=_mm512_mask_xor_epi64(insr,(__mmask8)flip,insr,ones);
    __m512i opn=_mm512_andnot_si512(ins,opnR), clo=_mm512_andnot_si512(ins,cloR);
    __m512i s1=_mm512_andnot_si512(ins,_mm512_or_si512(opnR,colR)), s2=_mm512_andnot_si512(ins,_mm512_or_si512(opnR,comR));
    __m512i sc=_mm512_ternarylogic_epi64(_mm512_or_si512(opnR,cloR),_mm512_or_si512(colR,comR),_mm512_or_si512(ws,q),0x01); // ~(a|b|c)
    __m512i fl=_mm512_or_si512(_mm512_slli_epi64(sc,1),_mm512_srli_epi64(lprev(sc,scprev),63)); scprev=sc;
    __m512i stt=_mm512_ternarylogic_epi64(sc,fl,ins,0x10);   // sc&~fl&~ins
    __m512i oq=_mm512_and_si512(quote,ins), SC=_mm512_andnot_si512(ins,quote);
    __m512i A,B; land2(s1,s2,ws,&c3,&A,&B);
    __m512i VS=_mm512_ternarylogic_epi64(stt,opn,oq,0xFE), Pm=_mm512_or_si512(A,B), sep=_mm512_andnot_si512(opn,_mm512_or_si512(s1,s2));
    gbv=_mm512_or_si512(gbv,_mm512_andnot_si512(Pm,VS));
    gbv=_mm512_ternarylogic_epi64(gbv,clo,_mm512_xor_si512(A,B),0xF8);   // gbv | (clo & (A^B))
    gbv=_mm512_ternarylogic_epi64(gbv,sep,Pm,0xF8);
    gbv=_mm512_ternarylogic_epi64(gbv,ctl,_mm512_andnot_si512(ins,ws),0xF4); // gbv | (ctl & ~(ws&~ins))
    _mm512_storeu_si512(GEV+(base>>6),_mm512_or_si512(VS,clo)); vNE=_mm512_add_epi64(vNE,_mm512_popcnt_epi64(_mm512_or_si512(VS,clo))); vNC=_mm512_add_epi64(vNC,_mm512_popcnt_epi64(_mm512_or_si512(opn,clo))); _mm512_storeu_si512(GSC+(base>>6),SC); _mm512_storeu_si512(GPC+(base>>6),_mm512_andnot_si512(B,A));
  }
  unsigned long _t2=__rdtsc();
  NEVT=_mm512_reduce_add_epi64(vNE); NCONT=_mm512_reduce_add_epi64(vNC);
  int smode=0;
  if(3*NCONT >= NEVT){ smode=1;
  { int64_t err=0; scal(s,end,GEV,GSC,GPC,tp,st,stl,QP,&err,&t,&d,&sslot,&cc,&inc,&bad,&nq);
    if(err==71) return (rr){71,0,0}; if(err) return (rr){0,0,(uint64_t)err}; }
  } else {
  { int64_t err=0; int64_t r=ev3(s,L,GEV,GSC,GPC,(end>>6)+1,tp,st,QP,QR,&nq,&err); if(r<0) return (rr){0,0,(uint64_t)err}; t=r; cc=2; }
  }
  TEV2+=__rdtsc()-_t2;
  { const uint8_t *e=s+L; __m512i z=_mm512_loadu_si512(e);
    __m512i p1=_mm512_loadu_si512(e-1), p2=_mm512_loadu_si512(e-2), p3=_mm512_loadu_si512(e-3);
    __m512i scx=_mm512_ternarylogic_epi32(_mm512_shuffle_epi8(T1H,_mm512_and_si512(_mm512_srli_epi16(p1,4),m15)), _mm512_shuffle_epi8(T1L,_mm512_and_si512(p1,m15)), _mm512_shuffle_epi8(T2H,_mm512_and_si512(_mm512_srli_epi16(z,4),m15)),0x80);
    __m512i must=_mm512_or_si512(_mm512_subs_epu8(p2,_mm512_set1_epi8((char)(0xe0-0x80))),_mm512_subs_epu8(p3,_mm512_set1_epi8((char)(0xf0-0x80))));
    uerr=_mm512_ternarylogic_epi32(uerr,_mm512_and_si512(must,_mm512_set1_epi8((char)0x80)),scx,0xF6);
    if(_mm512_test_epi8_mask(uerr,uerr)) return (rr){0,0,(uint64_t)-90}; }
  if(gb | _mm512_test_epi64_mask(gbv,gbv) | (bad&1) | d | (cc!=2) | (sslot>=0) | pinb | (c3&((1u<<9)|1u)) | hpend | pe | (needlow>=0)) return (rr){0,0,(uint64_t)-50};
  if(nq){ int e= smode ? numbatch_int(s,QP,QR,nq,1) : numbatch_int(s,QP,QR,nq,0); if(e) return (rr){0,0,(uint64_t)(int64_t)e}; }
  return (rr){0,0,(uint64_t)t};
}
