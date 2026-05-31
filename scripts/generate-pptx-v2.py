# -*- coding: utf-8 -*-
js = []
def s(x): js.append(x)

# SLIDE 4
s('// SLIDE 4')
s('const s4=addContent("Tại sao các giải pháp AI phổ biến không phù hợp?");pg(s4,4);')
s('const limits=[{icon:"'", + chr(0x1F310) + "'",title:"Yêu cầu Internet liên tục",desc:"Mỗi câu hỏi được gửi đến máy chủ ở nước ngoài",color:C.red},{icon:"'", + chr(0x2753) + "'",title:"Không biết thông tin nội bộ",desc:"AI như ChatGPT, Gemini không được đào tạo trên tài liệu đơn vị",color:C.red},{icon:"'", + chr(0x1F4B0) + "'",title:"Yêu cầu máy tính đắt tiền",desc:"Cần card NVIDIA 8-24 GB, chi phí hàng chục triệu",color:C.orange},{icon:"📚",title:"Không cập nhật được tài liệu mới",desc:"Muốn thêm tài liệu phải huấn luyện lại toàn bộ",color:C.gray}];')

with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(js))
print('done:', len(js))
