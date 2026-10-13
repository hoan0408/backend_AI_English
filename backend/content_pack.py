"""Reviewed, original learning material for the existing six-topic curriculum.

No database access here. Tuples use explicit meanings, examples and rationales;
the importer rotates answer positions, never infers answers from an LLM.
"""

TOPICS = {
    1: ("Daily Greetings & Introductions", "Beginner"),
    2: ("Food, Drinks & Restaurant", "Beginner"),
    3: ("Travel & Hotel Booking", "Intermediate"),
    4: ("Job Interview & Career", "Intermediate"),
    5: ("Artificial Intelligence & Tech", "Advanced"),
    6: ("Climate Change & Environment", "Advanced"),
}
LESSONS = {
    1: (1, "Meeting a New Colleague", "SPEAKING"),
    2: (1, "Talking About Hobbies", "SPEAKING"),
    3: (2, "Ordering Coffee at Starbucks", "SPEAKING"),
    4: (2, "Dinner Table Conversation", "SPEAKING"),
    5: (3, "Checking In at Hotel Reception", "SPEAKING"),
    6: (3, "Asking for Directions in London", "SPEAKING"),
    7: (4, "Job Interview - Strengths & Experience", "SPEAKING"),
    8: (4, "Write a Professional Cover Letter", "WRITING"),
    9: (5, "Debating AI in the Workforce", "SPEAKING"),
    10: (5, "Impact of Social Media Essay", "WRITING"),
    11: (6, "Discussing Renewable Energy Solutions", "SPEAKING"),
    12: (6, "Global Warming IELTS Task 2 Essay", "WRITING"),
}

# Roles are displayed in the lesson overview. Only the dialogue is spoken/scored.
NEW_DIALOGUES = {
    4: [
        ("Anna: This soup is delicious. Did you make it?", "Anna: Món súp này ngon quá. Bạn tự nấu à?"),
        ("David: Yes, I did. Would you like some more?", "David: Đúng vậy. Bạn có muốn dùng thêm không?"),
        ("Anna: Yes, please. Could you pass me the bread?", "Anna: Có, cảm ơn bạn. Bạn đưa giúp tôi bánh mì nhé?"),
        ("David: Of course. Here you are.", "David: Tất nhiên rồi. Của bạn đây."),
        ("Anna: Thank you. Do we have any water?", "Anna: Cảm ơn bạn. Chúng ta có nước uống không?"),
        ("David: Yes, there is a bottle on the table.", "David: Có, trên bàn có một chai nước."),
    ],
    6: [
        ("Tom: Excuse me. Could you tell me how to get to the station?", "Tom: Xin lỗi, bạn có thể chỉ cho tôi đường đến nhà ga không?"),
        ("Sarah: Certainly. Go straight ahead and turn left at the traffic lights.", "Sarah: Được chứ. Đi thẳng rồi rẽ trái ở chỗ đèn giao thông."),
        ("Tom: Should I cross the road there?", "Tom: Tôi có cần băng qua đường ở đó không?"),
        ("Sarah: Yes. Use the pedestrian crossing, then walk past the bank.", "Sarah: Có. Hãy đi qua vạch sang đường dành cho người đi bộ, rồi đi qua ngân hàng."),
        ("Tom: Is the station opposite the bank?", "Tom: Nhà ga có nằm đối diện ngân hàng không?"),
        ("Sarah: No, it is next to the bank. It is about a five-minute walk from here.", "Sarah: Không, nhà ga nằm cạnh ngân hàng. Từ đây đi bộ đến đó mất khoảng năm phút."),
    ],
    11: [
        ("Alex: Solar and wind power can reduce our reliance on fossil fuels.", "Alex: Điện mặt trời và điện gió có thể giảm sự phụ thuộc của chúng ta vào nhiên liệu hóa thạch."),
        ("Sarah: Yes, but their electricity output varies with weather conditions.", "Sarah: Đúng, nhưng sản lượng điện của chúng thay đổi theo điều kiện thời tiết."),
        ("Alex: Energy storage can help balance supply and demand.", "Alex: Việc lưu trữ năng lượng có thể giúp cân bằng cung và cầu."),
        ("Sarah: We also need investment in the grid to deliver power reliably.", "Sarah: Chúng ta cũng cần đầu tư vào lưới điện để cung cấp điện một cách ổn định."),
        ("Alex: Improving energy efficiency would reduce the amount of power we need.", "Alex: Nâng cao hiệu quả sử dụng năng lượng sẽ giảm lượng điện chúng ta cần."),
        ("Sarah: Agreed. A practical plan should consider costs and local conditions.", "Sarah: Tôi đồng ý. Một kế hoạch khả thi nên cân nhắc chi phí và điều kiện địa phương."),
    ],
}

WRITING = {
    8: {
        "prompt": "Write a cover letter applying for a junior software developer position. Introduce yourself, describe two relevant skills, give one specific example of a project or experience, and explain why you want the role. End with a polite request for an interview.",
        "translation": "Viết thư ứng tuyển vị trí lập trình viên phần mềm mới vào nghề. Giới thiệu bản thân, nêu hai kỹ năng phù hợp, đưa ra một ví dụ cụ thể về dự án hoặc kinh nghiệm và giải thích vì sao bạn muốn ứng tuyển. Kết thư bằng lời đề nghị phỏng vấn lịch sự.",
        "guidance": "Suggested length: 120–180 words. Use a professional tone. Organise your letter into an opening, a paragraph about your skills and evidence, and a closing. Use the present simple for current skills and the past simple for completed projects. This is job-application practice, not an IELTS essay.",
        "sample": "Dear Hiring Manager,\n\nI am writing to apply for the junior software developer position at your company. I recently completed a degree in computer science and would welcome the opportunity to contribute to your team.\n\nI have practical experience with Python and relational databases. For my final-year project, I developed a small booking application with two classmates. I designed the database, built several API endpoints, and wrote tests to check the main features. This experience also taught me how to communicate clearly and respond to feedback.\n\nI am interested in this role because I would like to develop reliable software while learning from experienced colleagues. I would be pleased to discuss my application in an interview. Thank you for your time and consideration.\n\nYours sincerely,\nLinh Nguyen",
    },
    10: {
        "prompt": "Social media makes it easier to stay in contact, but it can also create problems in everyday life. Discuss the advantages and disadvantages of using social media, and suggest ways to reduce its negative effects.",
        "translation": "Mạng xã hội giúp việc giữ liên lạc dễ dàng hơn, nhưng cũng có thể gây ra vấn đề trong đời sống hằng ngày. Thảo luận ưu điểm, nhược điểm của việc sử dụng mạng xã hội và đề xuất cách giảm tác động tiêu cực.",
        "guidance": "Suggested length: 250–300 words. Use an introduction, body paragraphs covering benefits, drawbacks and solutions, and a conclusion. Support your points with examples. Use cautious language such as 'can' and 'may' instead of making claims that apply to everyone. Do not invent research statistics.",
        "sample": "Social media has become a common way to communicate and share information. Although it offers convenient ways to maintain relationships, using it without clear limits can create difficulties. Its benefits and drawbacks therefore need to be considered together.\n\nOne advantage is that people can stay in touch across long distances. A student living abroad, for example, can exchange messages and photographs with family members at home. Online groups can also help people find others who share their interests. When used carefully, these groups provide opportunities to exchange ideas and learn about unfamiliar topics.\n\nHowever, social media can interrupt daily activities. Someone who checks notifications while studying may find it difficult to concentrate on a complex task. Another concern is that online posts do not always give a complete picture of a person's life. Comparing an ordinary day with carefully selected images may leave some users feeling dissatisfied. In addition, misleading information can spread when people share posts without checking their sources.\n\nSeveral practical measures can reduce these problems. Users can set aside specific times to check their accounts and turn off unnecessary notifications. They can also follow a wider range of perspectives and verify important claims using reliable sources. Schools and families can encourage discussions about how online content is selected and presented. Finally, making time for face-to-face conversations helps ensure that online communication supports rather than replaces other relationships.\n\nIn conclusion, social media can connect people and support learning, but it requires thoughtful use. Clear limits, careful source checking and a balance between online and offline activities can help users benefit from it while reducing its disadvantages.",
    },
    12: {
        "prompt": "Some people believe that governments should prioritise investment in green infrastructure to address climate change. To what extent do you agree or disagree? Give reasons for your answer and include relevant examples from your knowledge or experience.",
        "translation": "Một số người cho rằng chính phủ nên ưu tiên đầu tư vào cơ sở hạ tầng xanh để ứng phó với biến đổi khí hậu. Bạn đồng ý hay không đồng ý ở mức độ nào? Giải thích và đưa ra ví dụ phù hợp từ hiểu biết hoặc trải nghiệm của bạn.",
        "guidance": "IELTS-style Task 2 practice: write at least 250 words; allow about 40 minutes if practising under exam conditions. State your position clearly and develop it throughout the essay. Possible examples of green infrastructure include reliable public transport, energy-efficient public buildings and renewable electricity networks. Acknowledge a reasonable counterargument. You do not need specialist knowledge or invented statistics. This is an original practice task, not an official IELTS question.",
        "sample": "Investment in green infrastructure is often proposed as a response to climate change. I largely agree that governments should give it a high priority because public systems can influence how entire communities use energy. However, projects must be selected carefully and should not prevent governments from meeting other essential needs.\n\nOne reason to prioritise this investment is that individuals cannot build many of the systems they need on their own. A commuter may wish to drive less, but this is difficult if public transport is unreliable. By improving bus and rail services, a government can make lower-emission travel a practical option for more people. Similarly, improving the energy efficiency of public buildings can reduce the energy required to operate schools and hospitals.\n\nA second reason is that infrastructure decisions have long-term effects. Buildings and transport networks are often used for many years. Considering energy use when they are designed can therefore avoid costly changes later. Investment in electricity networks can also support the use of renewable power, although planners must account for variations in supply and the needs of local communities.\n\nNevertheless, green infrastructure is not automatically the best use of every public budget. A project may be expensive, poorly located or difficult to maintain. Governments also have responsibilities such as providing healthcare and education. They should compare the likely benefits and costs of proposed projects, consult residents and choose realistic ways to fund them. In some places, improving an existing service may be more useful than building an entirely new one.\n\nIn conclusion, green infrastructure deserves substantial government attention because it can make sustainable choices more accessible and shape energy use over time. I support prioritising it as part of a balanced public investment programme, with transparent planning and careful attention to local needs.",
    },
}

# (word/phrase, Vietnamese meaning, original example). All are tied to their lesson.
VOCABULARY = {
    1: [
        ("colleague", "đồng nghiệp", "My colleague helped me set up my computer."),
        ("specialist", "chuyên viên; chuyên gia", "Anna is a marketing specialist."),
        ("team", "nhóm; đội", "Welcome to our team."),
        ("desk", "bàn làm việc", "My desk is next to yours."),
        ("next to", "bên cạnh", "The printer is next to my desk."),
        ("set up", "thiết lập; chuẩn bị để sử dụng", "Can you help me set up my computer?"),
        ("kind", "tốt bụng", "That is very kind of you."),
        ("grab a coffee", "đi uống cà phê (cách nói thân mật)", "Shall we grab a coffee after work?"),
    ],
    2: [
        ("free time", "thời gian rảnh", "I read books in my free time."),
        ("hobby", "sở thích", "Reading is my favourite hobby."),
        ("badminton", "môn cầu lông", "We play badminton on Saturdays."),
        ("usually", "thường; thông thường", "I usually read before bed."),
        ("how often", "bao lâu một lần; thường xuyên đến mức nào", "How often do you play badminton?"),
        ("twice a week", "hai lần mỗi tuần", "I exercise twice a week."),
        ("weekend", "cuối tuần", "I play badminton at the weekend."),
        ("partner", "người cùng tham gia; bạn đồng hành", "I am looking for a badminton partner."),
    ],
    3: [
        ("barista", "nhân viên pha chế cà phê", "The barista made my coffee."),
        ("iced", "có đá; dùng lạnh với đá", "I would like an iced coffee."),
        ("oat milk", "sữa yến mạch", "Can I have oat milk in my latte?"),
        ("latte", "cà phê espresso pha với sữa", "She ordered a latte."),
        ("size", "kích cỡ", "What size would you like?"),
        ("less ice", "ít đá hơn", "Could I have less ice, please?"),
        ("anything else", "thứ gì khác nữa", "Would you like anything else?"),
        ("pay by card", "thanh toán bằng thẻ", "Can I pay by card?"),
    ],
    4: [
        ("soup", "súp; món canh", "This soup is delicious."),
        ("delicious", "ngon", "The bread is delicious."),
        ("some more", "thêm một ít", "Would you like some more soup?"),
        ("pass", "đưa; chuyển cho ai", "Could you pass me the bread?"),
        ("bread", "bánh mì", "There is some bread on the table."),
        ("here you are", "của bạn đây; đây nhé", "Here you are. Enjoy your soup."),
        ("bottle", "chai", "There is a bottle of water on the table."),
        ("table", "bàn", "Please put the bread on the table."),
    ],
    5: [
        ("reservation", "việc đặt chỗ; đặt phòng", "I have a reservation for two nights."),
        ("under the name of", "được đặt dưới tên", "The reservation is under the name of Linh Nguyen."),
        ("receptionist", "nhân viên lễ tân", "The receptionist checked our booking."),
        ("check in", "làm thủ tục nhận phòng", "We would like to check in."),
        ("included", "được bao gồm", "Is breakfast included in the price?"),
        ("buffet", "bữa ăn tự chọn", "The hotel serves a breakfast buffet."),
        ("request", "yêu cầu; đề nghị", "Could I request a quiet room?"),
        ("high floor", "tầng cao", "I would prefer a room on a high floor."),
    ],
    6: [
        ("go straight ahead", "đi thẳng", "Go straight ahead for two minutes."),
        ("turn left", "rẽ trái", "Turn left at the traffic lights."),
        ("traffic lights", "đèn giao thông", "The bank is near the traffic lights."),
        ("pedestrian crossing", "chỗ sang đường dành cho người đi bộ", "Use the pedestrian crossing to cross the road."),
        ("walk past", "đi bộ qua, vượt qua một địa điểm", "Walk past the bank and stop at the station."),
        ("opposite", "đối diện", "The café is opposite the bank."),
        ("next to", "bên cạnh", "The station is next to the bank."),
        ("a five-minute walk", "quãng đường đi bộ mất năm phút", "The station is a five-minute walk from here."),
    ],
    7: [
        ("practical experience", "kinh nghiệm thực tế", "I have practical experience in backend development."),
        ("strength", "điểm mạnh", "Clear communication is one of my strengths."),
        ("under pressure", "dưới áp lực", "I stay calm when working under pressure."),
        ("analytical", "có khả năng phân tích", "An analytical approach helps me solve problems."),
        ("deadline", "hạn chót", "We completed the project before the deadline."),
        ("requirement", "yêu cầu", "We discussed each project requirement."),
        ("prioritise", "ưu tiên", "I prioritise the most important tasks."),
        ("core feature", "tính năng cốt lõi", "Booking a room is a core feature of the application."),
    ],
    8: [
        ("apply for", "ứng tuyển; nộp đơn xin", "I am writing to apply for the developer position."),
        ("position", "vị trí công việc", "I am interested in the advertised position."),
        ("relevant skill", "kỹ năng phù hợp với công việc", "Database design is a relevant skill for this role."),
        ("contribute", "đóng góp", "I hope to contribute to your team."),
        ("application", "đơn; hồ sơ ứng tuyển", "Thank you for considering my application."),
        ("interview", "cuộc phỏng vấn", "I would welcome the opportunity to attend an interview."),
        ("consideration", "sự xem xét; cân nhắc", "Thank you for your time and consideration."),
        ("Yours sincerely", "Trân trọng (lời kết thư trang trọng)", "Yours sincerely, Linh Nguyen"),
    ],
    9: [
        ("artificial intelligence", "trí tuệ nhân tạo", "Artificial intelligence can support some programming tasks."),
        ("replace", "thay thế", "A tool may change a task without replacing the whole job."),
        ("streamline", "tinh giản; làm quy trình hiệu quả hơn", "This tool can streamline routine work."),
        ("routine", "thường lệ; lặp lại theo quy trình", "Developers can automate some routine tasks."),
        ("architecture", "kiến trúc; cấu trúc thiết kế hệ thống", "The team discussed the system architecture."),
        ("adapt", "thích nghi", "Workers need time to adapt to new tools."),
        ("adaptability", "khả năng thích nghi", "Adaptability helps people respond to change."),
        ("assistant", "trợ lý; công cụ hỗ trợ", "AI can act as an assistant for a developer."),
    ],
    10: [
        ("stay in contact", "giữ liên lạc", "Social media helps friends stay in contact."),
        ("advantage", "ưu điểm; lợi thế", "Fast communication is one advantage of online platforms."),
        ("drawback", "nhược điểm", "Frequent interruptions are a possible drawback."),
        ("notification", "thông báo", "I turn off notifications while studying."),
        ("concentrate", "tập trung", "It is easier to concentrate without interruptions."),
        ("misleading", "gây hiểu lầm; làm hiểu sai", "A headline can be misleading."),
        ("verify", "kiểm chứng; xác minh", "Verify important claims before sharing them."),
        ("face-to-face", "trực tiếp; mặt đối mặt", "We make time for face-to-face conversations."),
    ],
    11: [
        ("renewable energy", "năng lượng tái tạo", "Solar power is a form of renewable energy."),
        ("fossil fuel", "nhiên liệu hóa thạch", "Coal is a fossil fuel."),
        ("reliance on", "sự phụ thuộc vào", "We can reduce our reliance on fossil fuels."),
        ("electricity output", "sản lượng điện", "Electricity output varies with weather conditions."),
        ("energy storage", "việc lưu trữ năng lượng", "Energy storage can help balance supply and demand."),
        ("grid", "lưới điện", "The grid delivers electricity to homes and businesses."),
        ("energy efficiency", "hiệu quả sử dụng năng lượng", "Better insulation can improve energy efficiency."),
        ("local conditions", "điều kiện địa phương", "A practical plan should consider local conditions."),
    ],
    12: [
        ("green infrastructure", "cơ sở hạ tầng phục vụ mục tiêu môi trường", "Green infrastructure can make sustainable choices more accessible."),
        ("investment", "sự đầu tư; khoản đầu tư", "Public transport requires long-term investment."),
        ("prioritise", "ưu tiên", "Governments must decide which projects to prioritise."),
        ("energy-efficient", "sử dụng năng lượng hiệu quả", "Energy-efficient buildings require less energy to operate."),
        ("counterargument", "lập luận phản biện", "The essay addresses a reasonable counterargument."),
        ("public budget", "ngân sách công", "A public budget must cover several essential services."),
        ("emission", "sự phát thải; lượng khí thải", "Reliable public transport can help reduce emissions from travel."),
        ("sustainable", "bền vững", "A sustainable plan considers future needs."),
    ],
}


def q(text, correct, wrong1, wrong2, wrong3, explanation):
    return {"text": text, "correct": correct, "wrong": [wrong1, wrong2, wrong3], "explanation": explanation}


# All questions have exactly one defensible answer. Dialogue questions quote/contextualise
# their source instead of requiring unsupported general knowledge or predictions.
QUIZZES = {
    1: [
        q("Trong môi trường làm việc, 'colleague' có nghĩa là gì?", "Đồng nghiệp", "Khách hàng", "Lễ tân", "Người pha chế", "Colleague là người làm việc cùng bạn; customer là khách hàng."),
        q("Anna nói 'I am Anna, the new marketing specialist.' Công việc của Anna là gì?", "Chuyên viên marketing", "Nhân viên lễ tân", "Giáo viên", "Đầu bếp", "Cụm 'marketing specialist' chỉ chuyên viên marketing."),
        q("Chọn lời đáp phù hợp khi gặp đồng nghiệp mới: 'Hello, I am Linh.'", "Nice to meet you, Linh.", "The bill, please.", "Turn left here.", "A room for two nights, please.", "Nice to meet you là lời chào phù hợp khi gặp ai lần đầu."),
        q("Hoàn thành câu: 'My desk is next _____ yours.'", "to", "at", "on", "from", "Cụm chỉ vị trí là next to: bên cạnh."),
        q("Trong bài, 'Shall we grab a coffee later?' là lời đề nghị gì?", "Cùng đi uống cà phê sau đó", "Đặt phòng khách sạn", "Đổi bàn làm việc", "Tuyển nhân viên mới", "Grab a coffee là cách nói thân mật về việc đi uống cà phê; Shall we dùng để đề nghị cùng làm việc gì."),
    ],
    2: [
        q("Câu hỏi 'How often do you play badminton?' hỏi về điều gì?", "Tần suất chơi cầu lông", "Địa điểm chơi cầu lông", "Giá vợt cầu lông", "Tên người chơi", "How often hỏi một hoạt động diễn ra thường xuyên đến mức nào."),
        q("'Twice a week' nghĩa là gì?", "Hai lần mỗi tuần", "Hai tuần một lần", "Một lần mỗi ngày", "Hai lần mỗi tháng", "Twice nghĩa là hai lần; a week xác định khoảng thời gian là một tuần."),
        q("Sarah nói: 'I really love reading books and playing badminton.' Sarah thích làm gì?", "Đọc sách và chơi cầu lông", "Nấu ăn và bơi", "Xem phim và chạy bộ", "Du lịch và hát", "Hai hoạt động được nêu là reading books và playing badminton."),
        q("Hoàn thành câu: 'I enjoy _____ books in my free time.'", "reading", "read", "to read", "reads", "Sau enjoy, dùng động từ dạng -ing: enjoy reading."),
        q("Trong 'a badminton partner', 'partner' chỉ ai?", "Người cùng chơi cầu lông", "Người bán cà phê", "Nhân viên khách sạn", "Khán giả xem thi đấu", "Trong ngữ cảnh này, partner là người cùng tham gia hoạt động."),
    ],
    3: [
        q("'Oat milk' là loại sữa nào?", "Sữa yến mạch", "Sữa bò", "Sữa dừa", "Sữa đậu nành", "Oat là yến mạch; oat milk là sữa yến mạch."),
        q("Chọn cách gọi đồ uống lịch sự.", "Can I get a latte, please?", "Give latte me yesterday.", "I latte getting please can.", "Latte is go station.", "Can I get ... please? là cấu trúc gọi món lịch sự trong hội thoại thân mật."),
        q("Nhân viên hỏi 'What size would you like?' Họ đang hỏi về điều gì?", "Kích cỡ đồ uống", "Phương thức thanh toán", "Tên khách hàng", "Giờ đóng cửa", "Size là kích cỡ; câu này hỏi khách muốn cỡ đồ uống nào."),
        q("'With less ice' nghĩa là gì?", "Với ít đá hơn", "Không có sữa", "Với nhiều đường hơn", "Với nước nóng hơn", "Less ice yêu cầu giảm lượng đá; không đồng nghĩa với hoàn toàn không có đá."),
        q("Khách nói 'Here is my card.' Trong ngữ cảnh thanh toán, khách định làm gì?", "Thanh toán bằng thẻ", "Thanh toán bằng tiền mặt", "Hủy đơn hàng", "Xin thêm bánh mì", "Card trong ngữ cảnh này là thẻ dùng để thanh toán."),
    ],
    4: [
        q("'Could you pass me the bread?' là lời yêu cầu gì?", "Đưa giúp bánh mì", "Nướng bánh mì", "Mua bánh mì", "Cắt bánh mì thành lát", "Pass me nghĩa là đưa hoặc chuyển cho tôi; câu không yêu cầu nấu hay mua."),
        q("Chọn lời đáp lịch sự khi bạn muốn ăn thêm: 'Would you like some more soup?'", "Yes, please.", "Turn right.", "At the station.", "By credit card.", "Yes, please là lời nhận lời lịch sự khi được mời dùng thêm."),
        q("Hoàn thành câu: 'There is _____ bread on the table.'", "some", "a", "many", "an", "Bread thường là danh từ không đếm được; some bread phù hợp, còn a/an/many không dùng trực tiếp như vậy."),
        q("David nói: 'There is a bottle on the table.' Chai nước nằm ở đâu?", "Trên bàn", "Dưới bàn", "Trong tủ lạnh", "Cạnh cửa", "On the table nghĩa là trên bàn."),
        q("Khi đưa bánh mì cho người khác, câu nào phù hợp?", "Here you are.", "How often?", "What size?", "Go straight ahead.", "Here you are thường dùng khi đưa thứ gì đó cho người khác."),
    ],
    5: [
        q("Trong khách sạn, 'reservation' nghĩa là gì?", "Việc đặt phòng trước", "Việc trả tiền boa", "Một món ăn", "Một tầng của tòa nhà", "Reservation trong ngữ cảnh khách sạn là việc đặt chỗ hoặc phòng trước."),
        q("'A reservation under the name of Robert Smith' được đặt dưới tên ai?", "Robert Smith", "Hilton", "Receptionist", "Deluxe", "Under the name of dùng để cho biết tên trên thông tin đặt chỗ."),
        q("'Is breakfast included?' hỏi điều gì?", "Bữa sáng có nằm trong gói/giá không", "Bữa sáng có ngon không", "Bữa sáng có phục vụ ngoài trời không", "Khách sạn có ở gần ga không", "Included nghĩa là được bao gồm; câu hỏi không hỏi về chất lượng hay địa điểm."),
        q("Trong bài, lễ tân nói bữa sáng được phục vụ 'from 6 AM to 10 AM'. Khung giờ nào đúng?", "Từ 6 giờ đến 10 giờ sáng", "Từ 6 giờ đến 10 giờ tối", "Từ 10 giờ sáng đến 6 giờ tối", "Suốt cả ngày", "AM chỉ thời gian trước buổi trưa; đây là thông tin của hội thoại, không phải giờ chung của mọi khách sạn."),
        q("Chọn yêu cầu nhận phòng ở tầng cao một cách lịch sự.", "Could I request a room on a high floor?", "Where is the coffee size?", "How often is your bread?", "I am turn left a room.", "Could I request ...? là cách đưa ra yêu cầu lịch sự; on a high floor là ở tầng cao."),
    ],
    6: [
        q("Chọn câu hỏi đường lịch sự.", "Could you tell me how to get to the station?", "Would you like more soup?", "Is breakfast included?", "What size would you like?", "Could you tell me how to get to ...? là mẫu câu hỏi cách đi đến một địa điểm."),
        q("Sarah nói: 'Go straight ahead and turn left at the traffic lights.' Sau khi đi thẳng, Tom cần làm gì?", "Rẽ trái ở đèn giao thông", "Rẽ phải ở ngân hàng", "Quay lại khách sạn", "Đi vào quán cà phê", "Turn left at the traffic lights xác định cả hướng rẽ và mốc địa điểm."),
        q("'Pedestrian crossing' là gì?", "Chỗ sang đường dành cho người đi bộ", "Bãi đỗ xe", "Quầy bán vé", "Lối đi dành riêng cho tàu", "Pedestrian là người đi bộ; crossing ở đây là nơi sang đường."),
        q("Trong bài, nhà ga nằm 'next to the bank'. Vị trí nào đúng?", "Cạnh ngân hàng", "Đối diện ngân hàng", "Bên trong ngân hàng", "Trên tầng cao của ngân hàng", "Next to là bên cạnh, khác với opposite là đối diện."),
        q("Chọn cách viết đúng: 'It is about _____ from here.'", "a five-minute walk", "a five-minutes walk", "an five-minute walk", "a five minute walks", "Trong cụm bổ nghĩa trước danh từ, five-minute dùng minute dạng số ít và có dấu nối."),
    ],
    7: [
        q("'Working under pressure' nghĩa là gì?", "Làm việc dưới áp lực", "Làm việc dưới tầng hầm", "Làm việc không có thời hạn", "Làm việc một mình", "Under pressure là thành ngữ chỉ trạng thái chịu áp lực."),
        q("Trong 'My biggest strength is staying calm', 'strength' có nghĩa gì?", "Điểm mạnh", "Mức lương", "Lịch làm việc", "Điểm yếu", "Trong phỏng vấn, strength chỉ phẩm chất hoặc khả năng nổi bật của ứng viên."),
        q("Hoàn thành câu: 'I have worked with Python _____ three years.'", "for", "since", "at", "from", "For dùng với khoảng thời gian (three years); since dùng với mốc bắt đầu."),
        q("'A tight deadline' nói đến điều gì?", "Hạn chót với ít thời gian để hoàn thành", "Một công việc không có hạn chót", "Một yêu cầu đã bị hủy", "Một buổi nghỉ dài", "Tight deadline nhấn mạnh thời gian hoàn thành hạn chế."),
        q("Trong bài, ứng viên nói 'I prioritize high-value core features'. Họ ưu tiên điều gì?", "Các tính năng cốt lõi có giá trị cao", "Mọi tính năng trang trí trước tiên", "Chỉ việc viết tài liệu quảng cáo", "Hoãn toàn bộ yêu cầu", "Prioritize/prioritise là hai cách viết Mỹ/Anh của cùng động từ: ưu tiên."),
    ],
    8: [
        q("Mục đích chính của cover letter là gì?", "Giới thiệu sự phù hợp của bạn với vị trí ứng tuyển", "Liệt kê mọi món ăn yêu thích", "Chỉ yêu cầu tăng lương", "Chỉ ghi địa chỉ công ty", "Thư ứng tuyển kết nối kỹ năng và kinh nghiệm của ứng viên với công việc cụ thể."),
        q("Chọn câu mở đầu phù hợp với thư ứng tuyển.", "I am writing to apply for the junior developer position.", "Hey, give me a job now!", "Turn left at the traffic lights.", "Could you pass me the bread?", "Câu mở đầu nêu rõ mục đích và vị trí ứng tuyển với giọng văn chuyên nghiệp."),
        q("Hoàn thành câu về một dự án đã kết thúc: 'Last year, I _____ a booking application.'", "developed", "develop", "am developing", "have develop", "Last year là thời gian quá khứ đã kết thúc, nên dùng quá khứ đơn: developed."),
        q("Chi tiết nào cung cấp bằng chứng cụ thể cho kỹ năng lập trình?", "I built API endpoints for a booking project.", "I am perfect at everything.", "I never need to learn anything.", "I like nice weather.", "Một hoạt động dự án cụ thể hỗ trợ cho nhận định về kỹ năng tốt hơn lời khẳng định chung chung."),
        q("Chọn câu kết lịch sự cho thư ứng tuyển.", "Thank you for your time and consideration.", "You must hire me today.", "What size would you like?", "No more soup for you.", "Câu cảm ơn thời gian và sự xem xét của nhà tuyển dụng phù hợp giọng văn chuyên nghiệp."),
    ],
    9: [
        q("Trong bài, 'streamline routine coding' nghĩa là gì?", "Làm công việc viết mã thường lệ hiệu quả hơn", "Xóa mọi công việc lập trình ngay lập tức", "Chỉ thay đổi màu màn hình", "Ngăn con người học lập trình", "Streamline nói đến tinh giản hoặc cải thiện quy trình; không có nghĩa là xóa hoàn toàn nghề nghiệp."),
        q("Sarah nói 'Not entirely' khi được hỏi AI có thay thế hoàn toàn lập trình viên không. Quan điểm của Sarah là gì?", "Không đồng ý với việc thay thế hoàn toàn", "Khẳng định mọi lập trình viên đã mất việc", "Không biết AI là gì", "Khẳng định AI không thể hỗ trợ việc nào", "Not entirely bác bỏ mức độ hoàn toàn, không phủ nhận mọi khả năng hỗ trợ của AI."),
        q("'Adaptability' là khả năng nào?", "Thích nghi với thay đổi", "Chỉ làm một việc theo cách cũ", "Tránh mọi công cụ mới", "Làm việc không giao tiếp", "Adaptability là khả năng điều chỉnh để đáp ứng điều kiện hoặc yêu cầu mới."),
        q("Chọn cách diễn đạt thận trọng về ảnh hưởng của AI.", "AI may automate some routine tasks.", "AI will certainly replace every worker tomorrow.", "AI always understands every problem perfectly.", "No worker will ever need to learn again.", "May và some thể hiện khả năng và phạm vi giới hạn; các câu còn lại khẳng định tuyệt đối không có căn cứ."),
        q("Hoàn thành câu: 'Developers must _____ to new tools.'", "adapt", "adapts", "adapting", "adapted", "Sau động từ khuyết thiếu must, dùng động từ nguyên mẫu không có to: must adapt."),
    ],
    10: [
        q("Đề bài yêu cầu bạn trình bày những phần nào?", "Ưu điểm, nhược điểm và cách giảm tác động tiêu cực", "Chỉ lịch sử của điện thoại", "Chỉ ưu điểm của mạng xã hội", "Chỉ một danh sách tên ứng dụng", "Đề yêu cầu discuss advantages and disadvantages và suggest ways to reduce negative effects."),
        q("'A drawback' có nghĩa gì?", "Một nhược điểm", "Một ưu điểm", "Một lời chào", "Một cách thanh toán", "Drawback là bất lợi hoặc nhược điểm."),
        q("Biện pháp nào trực tiếp giảm gián đoạn do thông báo khi học?", "Turn off unnecessary notifications.", "Check every notification immediately.", "Keep every app open while studying.", "Share posts without reading them.", "Tắt thông báo không cần thiết giảm nguồn gây gián đoạn trực tiếp."),
        q("Chọn nhận định có phạm vi thận trọng, phù hợp văn nghị luận.", "Frequent notifications can interrupt concentration.", "Social media destroys every relationship.", "Every online post is false.", "All users are always unhappy.", "Can thể hiện tác động có thể xảy ra; các câu còn lại khái quát tuyệt đối về mọi người hoặc mọi bài đăng."),
        q("Bạn nên làm gì trước khi chia sẻ một nhận định quan trọng trên mạng?", "Verify it using reliable sources.", "Assume it is true because it is popular.", "Invent a statistic to support it.", "Ignore where it came from.", "Verify là kiểm chứng; độ phổ biến không tự bảo đảm tính chính xác."),
    ],
    11: [
        q("Cặp nào gồm hai nguồn năng lượng tái tạo được nêu trong bài?", "Solar and wind", "Coal and oil", "Oil and natural gas", "Coal and natural gas", "Solar và wind là năng lượng mặt trời và gió; các phương án khác là nhiên liệu hóa thạch."),
        q("Theo hội thoại, sản lượng điện mặt trời và điện gió thay đổi theo yếu tố nào?", "Weather conditions", "The spelling of a company name", "The colour of a desk", "A customer's coffee size", "Their electricity output varies with weather conditions là thông tin trực tiếp trong bài."),
        q("Theo bài, energy storage có thể giúp làm gì?", "Balance supply and demand", "Guarantee unlimited electricity at zero cost", "Remove the need for every power network", "Make the weather constant", "Lưu trữ có thể hỗ trợ cân bằng cung và cầu; bài không khẳng định điện vô hạn hay không cần lưới điện."),
        q("'The grid' trong ngữ cảnh điện năng là gì?", "Mạng lưới truyền và phân phối điện", "Một danh sách món ăn", "Một loại nhiên liệu hóa thạch", "Một kỹ năng phỏng vấn", "Grid là lưới điện, giúp đưa điện đến nơi sử dụng."),
        q("'Improving energy efficiency' nhằm đạt điều gì?", "Dùng ít năng lượng hơn để đạt cùng kết quả hữu ích", "Luôn dùng nhiều năng lượng hơn", "Ngừng mọi dịch vụ công", "Chỉ thay đổi tên thiết bị", "Hiệu quả năng lượng tốt hơn giảm năng lượng cần dùng cho cùng một dịch vụ hoặc kết quả."),
    ],
    12: [
        q("Dạng đề 'To what extent do you agree or disagree?' yêu cầu điều gì?", "Nêu và phát triển mức độ đồng ý hoặc không đồng ý", "Chỉ chép lại đề", "Chỉ liệt kê từ mới", "Tránh thể hiện quan điểm", "Đây là dạng bài yêu cầu lập trường rõ ràng và lý do hỗ trợ cho lập trường đó."),
        q("Trong bài luyện IELTS-style Task 2 này, độ dài tối thiểu là bao nhiêu?", "250 words", "50 words", "100 words", "150 words", "IELTS Writing Task 2 yêu cầu tối thiểu 250 từ; 150 từ là mức tối thiểu của Task 1."),
        q("Ví dụ nào phù hợp với green infrastructure theo hướng dẫn của bài?", "Energy-efficient public buildings", "A larger car park with no environmental measures", "More disposable plastic packaging", "A new advertising slogan alone", "Tòa nhà công sử dụng năng lượng hiệu quả là ví dụ cơ sở hạ tầng hỗ trợ mục tiêu môi trường."),
        q("Một counterargument trong bài nghị luận có vai trò gì?", "Trình bày một lập luận phản biện để xem xét hoặc trả lời", "Thay thế toàn bộ phần kết luận bằng số liệu bịa", "Lặp lại một từ ở mọi câu", "Tránh mọi ý kiến khác", "Counterargument là lập luận phản biện; xem xét và trả lời nó có thể làm lập luận cân bằng hơn."),
        q("Chọn nhận định có giới hạn hợp lý về giao thông công cộng.", "Reliable public transport can make lower-emission travel more accessible.", "Every new bus system eliminates all emissions immediately.", "Transport investment has no costs anywhere.", "Every community needs exactly the same project.", "Can biểu thị khả năng; phương án đúng tránh các khẳng định tuyệt đối và không bỏ qua điều kiện địa phương."),
    ],
}


def validate_pack():
    """Structural checks supplement the editorial review documented in CONTENT_REVIEW.md."""
    assert set(VOCABULARY) == set(QUIZZES) == set(LESSONS)
    assert set(NEW_DIALOGUES) == {4, 6, 11}
    assert set(WRITING) == {8, 10, 12}
    for lesson_id, items in VOCABULARY.items():
        assert len(items) == 8, lesson_id
        assert len({item[0].casefold() for item in items}) == 8
        assert all(all(part.strip() for part in item) for item in items)
    for lesson_id, questions in QUIZZES.items():
        assert len(questions) == 5, lesson_id
        assert len({item['text'] for item in questions}) == 5
        for item in questions:
            options = [item['correct'], *item['wrong']]
            assert len(options) == len({value.strip().casefold() for value in options}) == 4
            assert item['text'].strip() and item['explanation'].strip()
    for items in NEW_DIALOGUES.values():
        assert len(items) == 6
        assert all(text.strip() and translation.strip() for text, translation in items)
    for lesson_id, task in WRITING.items():
        assert all(task[field].strip() for field in ['prompt', 'translation', 'guidance', 'sample'])
        word_count = len(task['sample'].split())
        assert 120 <= word_count <= 180 if lesson_id == 8 else 250 <= word_count <= 350
    return {'new_spoken_sentences': 18, 'writing_tasks': 3, 'questions': 60, 'vocabulary_items': 96}


if __name__ == '__main__':
    print(validate_pack())
